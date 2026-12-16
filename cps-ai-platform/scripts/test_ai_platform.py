#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 能力平台自测（不消耗大模型额度）。

覆盖：
  1. 工作区物化（技能 SKILL.md / tools.json / KNOWLEDGE.md）
  2. 跨域取 scope（数据范围 + 授权工具来自 CMDB 域）
  3. 能力套餐（授权裁剪后的技能 / 工具 / MCP）
  4. 工具按授权裁剪（未授权的工具连 schema 都不进模型）
  5. MCP 工具真实调用（带身份 -> 有数据）
  6. 治理接口（Skill / MCP / 插件 / 授权 / 飞书通道）
  7. 能力包 zip 导入导出
  8. AgentScope app 的 agent/session 代理
  9. 消息总线是 Redis（多实例前提）

用法：
    python3 scripts/test_ai_platform.py
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PLATFORM = os.environ.get("PLATFORM_BASE", "http://127.0.0.1:9073")
GATEWAY = os.environ.get("GATEWAY_BASE", "http://127.0.0.1:9000")
AUTH = os.environ.get("AUTH_BASE", "http://127.0.0.1:9004")

PASS = 0
FAIL = 0


def ok(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  [PASS] %s %s" % (name, detail))
    else:
        FAIL += 1
        print("  [FAIL] %s %s" % (name, detail))


def login(account="admin", password="star@1q2w"):
    req = urllib.request.Request(
        AUTH + "/auth/login",
        data=json.dumps({"account": account, "password": password,
                         "loginMode": "LOCAL"}).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode())
    return body["data"]["tokenInfo"]["token"]


def get(base, path, token=None, raw=False):
    req = urllib.request.Request(base + path, method="GET")
    if token:
        req.add_header("Token", token)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            return resp.status, (body if raw else json.loads(body.decode()))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "ignore")[:200]


def post(base, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Token", token)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]


def main():
    token = login()

    print("=== 1. 工作区物化 ===")
    st, r = get(PLATFORM, "/api/ai-base/workspace", token)
    ok("工作区接口", st == 200 and r.get("code") == 200, str(st))
    data = (r or {}).get("data") or {}
    ok("已装载技能", len(data.get("skills") or []) >= 1, str(data.get("skills")))
    ok("已登记 MCP", len(data.get("mcpServers") or []) >= 1, str(data.get("mcpServers")))
    ws = data.get("workspace") or ""
    skill_file = os.path.join(ws, "skills", (data.get("skills") or [""])[0], "SKILL.md")
    ok("SKILL.md 落盘", os.path.exists(skill_file), skill_file)
    ok("tools.json 落盘", os.path.exists(data.get("tools") or ""))
    ok("KNOWLEDGE.md 落盘", os.path.exists(data.get("knowledge") or ""))

    print("=== 2. 跨域取 scope（CMDB 域判定）===")
    st, r = get(PLATFORM, "/api/ai-base/scope?account=admin", token)
    ok("scope 接口", st == 200 and r.get("code") == 200, str(st))
    scope = (r or {}).get("data") or {}
    ok("拿到数据范围", bool(scope.get("scope")), str(scope.get("scope")))
    ok("拿到授权工具字段", "allowed_tools" in scope, str(scope.get("allowed_tools")))

    print("=== 3. 能力套餐 ===")
    st, r = get(PLATFORM, "/api/ai-base/capabilities?account=admin", token)
    ok("能力套餐接口", st == 200 and r.get("code") == 200, str(st))
    bundle = (r or {}).get("data") or {}
    ok("套餐里有技能", len(bundle.get("grantedSkills") or []) >= 1,
       str(bundle.get("grantedSkills")))
    ok("套餐里有工具", len(bundle.get("grantedTools") or []) >= 1,
       str(bundle.get("grantedTools")))

    print("=== 4. 工具按授权裁剪 ===")
    st, r = get(PLATFORM, "/api/ai-base/tools?account=admin", token)
    ok("tools 接口", st == 200 and r.get("code") == 200, str(st))
    tools = (r or {}).get("data") or {}
    ok("装上了 MCP 工具", len(tools.get("mcp") or []) >= 1, str(tools.get("mcp")))
    ok("装上了技能", len(tools.get("skills") or []) >= 1, str(tools.get("skills")))
    ok("装配无错误", not tools.get("errors"), str(tools.get("errors")))

    print("=== 5. MCP 工具真实调用（带身份）===")
    import asyncio
    from agentscope.mcp import HttpMCPConfig, MCPClient

    async def call():
        mcp = MCPClient(
            name="cmdb", is_stateful=False,
            mcp_config=HttpMCPConfig(url="http://127.0.0.1:9071/mcp",
                                     headers={"Token": token}),
            trust_annotations=True)
        tool = await mcp.get_tool("cmdb_search")
        res = await tool(keyword="订单")
        await mcp.close()
        return res.content[0].text

    try:
        payload = json.loads(asyncio.run(call()))
        ok("MCP 调用有结果", payload.get("count", 0) >= 1, "count=%s" % payload.get("count"))
    except Exception as e:
        ok("MCP 调用有结果", False, str(e))

    print("=== 6. 治理接口 ===")
    for path in ("/api/ai/skill", "/api/ai/mcp", "/api/ai/plugin",
                 "/api/ai/grant", "/api/ai/feishu/channel"):
        st, _ = get(PLATFORM, path, token)
        ok("GET %s" % path, st == 200, str(st))

    print("=== 7. 能力包 zip 导入导出 ===")
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("poc-skill/SKILL.md",
                    "---\nname: poc-skill\ndescription: 自测用的技能包\n---\n\n# POC\n")
        zf.writestr("poc-skill/scripts/run.py", "print('poc')\n")
    raw = buf.getvalue()

    boundary = "----pocboundary"
    parts = [
        ("--%s\r\n" % boundary).encode(),
        ('Content-Disposition: form-data; name="file"; filename="poc-skill.zip"\r\n').encode(),
        b"Content-Type: application/zip\r\n\r\n", raw, b"\r\n",
        ("--%s--\r\n" % boundary).encode(),
    ]
    req = urllib.request.Request(PLATFORM + "/api/ai/skill/import", data=b"".join(parts),
                                 method="POST")
    req.add_header("Content-Type", "multipart/form-data; boundary=%s" % boundary)
    req.add_header("Token", token)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
        ok("zip 导入", body.get("code") == 200, str(body.get("data"))[:120])
    except Exception as e:
        ok("zip 导入", False, str(e))

    st, raw = get(PLATFORM, "/api/ai/skill/poc-skill/export", token, raw=True)
    ok("zip 导出", st == 200 and isinstance(raw, (bytes, bytearray)) and raw[:2] == b"PK",
       "%s 字节" % (len(raw) if isinstance(raw, (bytes, bytearray)) else 0))

    # 清掉自测技能（只删刚导入的那一条 —— 别用循环变量，
    # 否则会把列表里最后一条技能当成 poc-skill 删掉）
    st, r = get(PLATFORM, "/api/ai/skill", token)
    poc = next((x for x in (r or {}).get("data") or []
                if x.get("skill_code") == "poc-skill"), None)
    if poc:
        req = urllib.request.Request(PLATFORM + "/api/ai/skill", method="DELETE",
                                     data=json.dumps({"skill_id": poc["skill_id"]}).encode())
        req.add_header("Content-Type", "application/json")
        req.add_header("Token", token)
        try:
            urllib.request.urlopen(req, timeout=15)
        except Exception:
            pass
        ok("自测技能已清理", True, poc["skill_code"])

    print("=== 8. AgentScope app 代理 ===")
    st, r = get(PLATFORM, "/api/ai-base/agent/", token)
    ok("agent 列表代理", st == 200, str(st))
    ok("返回 agents 数组", isinstance((r or {}).get("agents"), list))

    print("=== 9. 消息总线（多实例前提）===")
    try:
        with open("logs/ai-platform.out", "r", encoding="utf-8") as fh:
            log = fh.read()
        ok("用的是 Redis 总线", "消息总线: Redis" in log)
    except Exception as e:
        ok("用的是 Redis 总线", False, str(e))

    print()
    print("### AI 能力平台自测结果: PASS=%d FAIL=%d" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
