# -*- coding: utf-8 -*-
"""把配置里的模型注册成 AgentScope app 的**凭据 + 模型**。

为什么需要这一步：
  平台自己的对话链路（``/api/ai-base/chat``）是直接从配置构造 ChatModel 的，
  不依赖凭据表；但 **WebUI 的模型选择器**（LlmSelect）是靠
  ``GET /credential/`` + ``GET /model/?provider=<type>`` 来列模型的，
  没有对应凭据就选不到模型，聊天页会报「没有可用模型」。

AgentScope 2.x 内置了 MiniMax 的凭据与模型实现：
  - 凭据类型 ``minimax_credential``（``agentscope.credential.MiniMaxCredential``）
  - 模型 ``MiniMaxChatModel``（type ``minimax_chat``），模型卡 MiniMax-M3 / M2.7
  - 走的是 MiniMax 的 **anthropic 兼容端点**（国内 https://api.minimaxi.com/anthropic）

所以这里做的事就是：拿配置里的 api-key / base-url / model，
在 AgentScope app 里建一份对应类型的凭据（已存在就不重复建）。
"""
import json
import os
import urllib.error
import urllib.request

from ai_platform import workspace as ws_mod


def _base(app_config):
    return (app_config.get("agentscope", {}) or {}).get("base-url", "").rstrip("/")


def _call(app_config, method, path, body=None, user_id="admin"):
    base = _base(app_config)
    if not base:
        raise RuntimeError("未配置 agentscope.base-url")
    url = base + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if user_id:
        req.add_header("X-User-ID", user_id)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "ignore")[:400]}
    except Exception as e:
        return 0, {"error": str(e)}


# provider（平台配置里的）→ (凭据类型, 模型实现类)
PROVIDER_MAP = {
    "minimax": ("minimax_credential", "minimax_chat"),
    "anthropic": ("anthropic_credential", "anthropic_chat"),
    "claude": ("anthropic_credential", "anthropic_chat"),
    "openai": ("openai_credential", "openai_chat"),
}


def credential_payload(app_config):
    """按平台配置算出「该建哪份凭据」。"""
    ai = app_config.get("ai", {}) or {}
    provider = (ai.get("provider") or "anthropic").lower()
    cred_type, model_class = PROVIDER_MAP.get(provider, PROVIDER_MAP["anthropic"])
    api_key = (ai.get("api-key") or "").strip()
    base_url = (ai.get("base-url") or "").strip()
    model = (ai.get("model") or "").strip()
    if not api_key:
        return None
    data = {
        "name": "%s-%s" % (provider, model or "default"),
        "type": cred_type,
        "api_key": api_key,
    }
    if base_url:
        data["base_url"] = base_url
    return {
        "data": data,
        "model": model,
        "model_class": model_class,
        "credential_type": cred_type,
    }


def ensure_chat_credential(app_config, user_id="admin"):
    """确保配置里的模型在 AgentScope app 里有凭据，返回 (credential_id, model_config)。

    已存在同名同类型的凭据就不重复创建（避免每次启动多一份）。
    """
    spec = credential_payload(app_config)
    if not spec:
        print("未配置 ai.api-key，跳过凭据注册（WebUI 里手动建凭据也能用）")
        return None

    st, body = _call(app_config, "GET", "/credential/", user_id=user_id)
    if st != 200:
        print("查凭据失败（HTTP %s）：%s" % (st, body))
        return None

    creds = body.get("credentials") or []
    want = spec["data"]
    for c in creds:
        d = c.get("data") or {}
        if d.get("type") != want["type"]:
            continue
        # 同类型 + 同名 → 复用
        if d.get("name") == want["name"]:
            _drop_duplicate_credentials(app_config, creds, c["id"], want)
            return c["id"], {
                "type": want["type"],
                "credential_id": c["id"],
                "model": spec["model"],
                "model_class": spec["model_class"],
                "parameters": {},
            }

    st, body = _call(app_config, "POST", "/credential/", body={"data": want}, user_id=user_id)
    if st not in (200, 201):
        print("创建凭据失败（HTTP %s）：%s" % (st, body))
        return None
    cred_id = body.get("credential_id") or (body.get("data") or {}).get("credential_id")
    print("已注册模型凭据：%s（%s / %s）" % (want["name"], want["type"], spec["model"]))
    _drop_duplicate_credentials(app_config, creds, cred_id, want)
    return cred_id, {
        "type": want["type"],
        "credential_id": cred_id,
        "model": spec["model"],
        "model_class": spec["model_class"],
        "parameters": {},
    }


def _drop_duplicate_credentials(app_config, creds, keep_id, want):
    """删掉「同一家服务、但类型不对」的旧凭据。

    踩过的坑：之前手工建了一份 anthropic_credential 指向 MiniMax 的 anthropic 兼容端点。
    WebUI 的模型选择器会列出**第一个凭据**的候选模型（全是 claude-*），
    新建会话默认就选了 claude-opus-4-6 → MiniMax 接口不认这个模型名 → 对话直接发不出去。
    所以这里把同 base_url、不同类型的旧凭据清掉，只留 minimax_credential。
    """
    base_url = (want or {}).get("base_url")
    if not base_url:
        return
    for c in creds or []:
        if c.get("id") == keep_id:
            continue
        d = c.get("data") or {}
        if d.get("type") == want.get("type"):
            continue
        if (d.get("base_url") or "").rstrip("/") != base_url.rstrip("/"):
            continue
        st, _ = _call(app_config, "DELETE", "/credential/%s" % c.get("id"), user_id="admin")
        if st in (200, 204):
            print("已清理类型不对的旧凭据：%s（%s）" % (d.get("name"), d.get("type")))


# ------------------------------------------------------------------ Agent / 会话

CMDB_AGENT_NAME = "CMDB 资源助手"
CMDB_AGENT_PROMPT = "你是 CMDB 资源查询助手。只能通过工具查询资源，不要凭空编造。"


def ensure_agent_model(app_config, user_id="admin", agent_name=CMDB_AGENT_NAME):
    """确保「CMDB 资源助手」这个 Agent 存在，且它的会话都绑定到配置里的模型。

    为什么必须做：
      AgentScope 的**模型是挂在会话上的**（session.config.chat_model_config），
      不是挂在 Agent 上的。官方 WebUI 新建会话时，如果没选模型就会取
      「凭据列表里第一个候选模型」—— 我们的凭据虽然指向 MiniMax，
      但类型是 anthropic_credential，候选模型全是 claude-*，
      于是拿 claude-fable-5-2 去打 MiniMax 的接口，**发消息必然失败**。

    所以这里做两件事：
      1. 用框架内置的 minimax_credential 类型建一份凭据（候选模型 = MiniMax-M3 等）；
      2. 把该 Agent 名下所有会话的 chat_model_config 刷成 MiniMax-M3。
    """
    cred = ensure_chat_credential(app_config, user_id=user_id)
    if not cred:
        return None
    cred_id, model_config = cred

    # 1) Agent：没有就建
    st, body = _call(app_config, "GET", "/agent/", user_id=user_id)
    agents = body.get("agents") or []
    agent = None
    for a in agents:
        if (a.get("data") or {}).get("name") == agent_name:
            agent = a
            break
    if agent is None:
        st, body = _call(app_config, "POST", "/agent/", body={
            "name": agent_name,
            "system_prompt": CMDB_AGENT_PROMPT,
        }, user_id=user_id)
        if st not in (200, 201):
            print("创建 Agent 失败（HTTP %s）：%s" % (st, body))
            return None
        agent_id = body.get("agent_id") or (body.get("data") or {}).get("id")
        print("已创建 Agent：%s（%s）" % (agent_name, agent_id))
    else:
        agent_id = agent["id"]

    # 2) 工作区自愈：AgentScope 按 agent_id 建工作区目录，
    #    里面缓存着复制进来的技能。老目录可能是用错配置生成的，
    #    会让对话在一开始就失败（reply 直接 error）。清掉让它按现在的
    #    skill_paths 重新播种。
    try:
        import shutil
        ws_dir = ws_mod.workspace_dir(app_config)
        agent_ws = os.path.join(ws_dir, "agents", agent_id)
        if os.path.isdir(agent_ws):
            shutil.rmtree(agent_ws, ignore_errors=True)
            print("已清理 Agent 的旧工作区（按当前技能配置重建）: %s" % agent_ws)
    except Exception as e:
        print("清理 Agent 工作区失败（不影响主服务）: %s" % e)

    # 3) 会话：模型刷成配置里的那个
    st, body = _call(app_config, "GET", "/sessions/?agent_id=%s" % agent_id, user_id=user_id)
    sessions = body if isinstance(body, list) else (body.get("sessions") or [])
    fixed = 0
    for s in sessions:
        sess = s.get("session") if isinstance(s, dict) and "session" in s else s
        sid = sess.get("id")
        cur = ((sess.get("config") or {}).get("chat_model_config") or {})
        if not sid:
            continue
        if cur.get("credential_id") == cred_id and cur.get("model") == model_config["model"]:
            continue
        # PATCH /sessions/{id} 需要带 agent_id 查询参数，否则 422
        st, resp = _call(app_config, "PATCH", "/sessions/%s?agent_id=%s" % (sid, agent_id),
                         body={"chat_model_config": model_config}, user_id=user_id)
        if st in (200, 204):
            fixed += 1
        else:
            print("会话 %s 的模型没改成（HTTP %s）：%s" % (sid, st, resp))
    if fixed:
        print("已把 %d 个会话的模型刷成 %s" % (fixed, model_config["model"]))
    return {"agent_id": agent_id, "credential_id": cred_id, "model_config": model_config}
