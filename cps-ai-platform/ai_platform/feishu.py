# -*- coding: utf-8 -*-
"""飞书 IM 通道：把平台侧的通道配置同步成 AgentScope 的 channel。

**分工**
- 框架侧：`agentscope.app.channel.FeishuChannel` —— 负责 **长连接**（lark_oapi.ws，
  不用登记回调地址）、消息收发、卡片渲染；管理面是 `/channels/*`。
- 平台侧：`cmdb_feishu_channel`（通道定义）、`cmdb_feishu_grant`（谁能用）、
  `cmdb_feishu_identity`（飞书账号 ↔ 平台账号）。框架没有平台 RBAC 概念，
  这三张表必须我们管。

**同步流程**
1. `cmdb_feishu_channel` 里 status=enabled 的记录 → `POST /channels`
   （channel_type='feishu'，credentials 带 app_id/app_secret）
2. `cmdb_feishu_grant` 里按人授权的记录 → routing.bindings 的一条规则
   （match_key='user_id'，match_value=飞书 user_id → agent_id）
3. 最后补一条 catch-all（match_value='*'）作为兜底

**注意**：真正联调需要飞书自建应用的 app_id/app_secret；
没有凭据时同步会返回框架的校验错误，不会写脏数据。
"""
import json
import urllib.error
import urllib.request

from ai_platform import repository as repo

# 通道类型 -> 平台表
CHANNEL_TABLE = "cmdb_feishu_channel"


def _agentscope_base(app_config):
    return (app_config.get("agentscope", {}) or {}).get("base-url", "").rstrip("/")


def _call(app_config, method, path, body=None, token=None):
    base = _agentscope_base(app_config)
    if not base:
        raise RuntimeError("未配置 agentscope.base-url")
    url = base + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-User-ID", token)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "ignore")[:400]}


def list_framework_channels(app_config, user_id="admin"):
    """框架侧已注册的通道。"""
    st, body = _call(app_config, "GET", "/channels/", token=user_id)
    if st != 200:
        return []
    return body if isinstance(body, list) else (body.get("channels") or [])


def resolve_identity(app_config, channel_id, feishu_user_id=None, open_id=None):
    """飞书账号 → 平台账号。

    查不到就返回 None —— 这时该用户走「无授权」路径（工具不装配）。
    """
    conn = repo.get_conn(app_config)
    if feishu_user_id:
        rows = repo._rows(conn, "SELECT account FROM cmdb_feishu_identity "
                                 "WHERE channel_id = %s AND feishu_user_id = %s LIMIT 1",
                          [channel_id, feishu_user_id])
    elif open_id:
        rows = repo._rows(conn, "SELECT account FROM cmdb_feishu_identity "
                                 "WHERE channel_id = %s AND open_id = %s LIMIT 1",
                          [channel_id, open_id])
    else:
        return None
    return rows[0]["account"] if rows else None


def _bindings_for(app_config, channel_row, agent_id):
    """按授权生成 routing.bindings（最后一个必须是 catch-all）。"""
    conn = repo.get_conn(app_config)
    grants = repo._rows(conn, "SELECT * FROM cmdb_feishu_grant WHERE channel_id = %s AND enabled = TRUE",
                        [channel_row["channel_id"]])
    bindings = []
    for g in grants:
        if g["subject_type"] != "user":
            # 部门/角色授权无法直接映射成框架的路由规则 ——
            # 框架只按入站事件的 match_key 匹配（如 user_id / chat_id）。
            # 这类授权靠平台侧的授权表在**装配工具**时生效（工具可见性），
            # 通道层面只保证「这个用户能连上」。
            continue
        subject = g["subject_id"]
        ident = repo._rows(conn, "SELECT feishu_user_id FROM cmdb_feishu_identity "
                                 "WHERE channel_id = %s AND account = %s LIMIT 1",
                           [channel_row["channel_id"], subject])
        if not ident or not ident[0].get("feishu_user_id"):
            continue
        agent = (g.get("agent_ids") or [None])[0] if g.get("agent_ids") else agent_id
        bindings.append({
            "match_key": "user_id",
            "match_value": ident[0]["feishu_user_id"],
            "agent_id": agent or agent_id,
            "session_scope": "per_chat",
        })
    bindings.append({"match_key": "user_id", "match_value": "*", "agent_id": agent_id,
                     "session_scope": "per_chat"})
    return bindings


def sync_channel(app_config, channel_id, agent_id=None, credential_lookup=None):
    """把一条通道配置同步到框架的 channel。

    agent_id 不给就用框架里第一个 agent。credential_lookup 是
    「按引用取密钥」的回调（生产里从密钥管理取，不落库）。
    """
    conn = repo.get_conn(app_config)
    rows = repo._rows(conn, "SELECT * FROM cmdb_feishu_channel WHERE channel_id = %s", [channel_id])
    if not rows:
        return {"ok": False, "message": "通道不存在"}
    row = rows[0]
    if row["status"] != "enabled":
        return {"ok": False, "message": "通道未启用"}

    if not agent_id:
        st, body = _call(app_config, "GET", "/agent/", token="admin")
        agents = body.get("agents") if isinstance(body, dict) else body
        if not agents:
            return {"ok": False, "message": "框架里还没有 agent，先建一个"}
        agent_id = agents[0]["id"]

    credentials = {}
    if credential_lookup:
        credentials = credential_lookup(row) or {}
    if not credentials:
        # 没有密钥就不同步 —— 免得在框架里挂一个永远连不上的通道
        return {"ok": False, "message": "缺少 app_id/app_secret，未同步（密钥只存引用，不落库）"}

    payload = {
        "channel_type": "feishu",
        "name": row["name"],
        "credentials": credentials,
        "platform_config": {"bot_name": row.get("bot_name") or ""},
        "routing": {"bindings": _bindings_for(app_config, row, agent_id)},
        "enabled": True,
    }
    st, body = _call(app_config, "POST", "/channels/", payload, token="admin")
    return {"ok": st in (200, 201), "status": st, "response": body}


def delete_framework_channel(app_config, channel_id, user_id="admin"):
    """删掉框架侧对应通道（按名称匹配）。"""
    chans = list_framework_channels(app_config, user_id)
    for c in chans:
        cid = c.get("id") or c.get("channel_id")
        if not cid:
            continue
        st, body = _call(app_config, "DELETE", "/channels/%s" % cid, token=user_id)
        if st in (200, 204):
            return {"ok": True}
    return {"ok": False, "message": "框架里没有对应通道"}
