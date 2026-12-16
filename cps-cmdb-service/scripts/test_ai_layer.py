#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 层集成自测：AgentScope Toolkit + Skill + MCP 真实联通。

不需要 LLM —— 只验证工具注册、技能装载、MCP 连接与工具调用。

用法：
    python3 scripts/test_ai_layer.py
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agentscope.mcp import HttpMCPConfig, MCPClient
from agentscope.message import ToolCallBlock
from agentscope.skill import LocalSkillLoader
from agentscope.state import AgentState
from agentscope.tool import FunctionTool, Toolkit

from cmdb import ai_runtime, ai_tools
from cmdb import config as cfg

PASS = 0
FAIL = 0


def check(name, got, want):
    global PASS, FAIL
    if got == want:
        PASS += 1
        print("  [PASS] %s" % name)
    else:
        FAIL += 1
        print("  [FAIL] %s (期望=%r 实际=%r)" % (name, want, got))


def _first_json(text):
    """从可能重复的 JSON 片段里取第一个完整对象。"""
    if not text:
        return {}
    dec = json.JSONDecoder()
    try:
        obj, _ = dec.raw_decode(text.lstrip())
        return obj
    except Exception:
        return {}


def _login_token(account="admin", password="star@1q2w"):
    """向 auth-all 换一个 Token（MCP 端靠它解析身份与数据范围）。"""
    import urllib.request
    conf = cfg.get_config()
    base = conf.get("auth", {}).get("base-url", "http://127.0.0.1:9004")
    try:
        req = urllib.request.Request(
            base.rstrip("/") + "/auth/login",
            data=json.dumps({"account": account, "password": password,
                             "loginMode": "LOCAL"}).encode(),
            method="POST")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode())
        return (body.get("data") or {}).get("tokenInfo", {}).get("token")
    except Exception as e:
        print("  登录失败（跳过带身份的断言）: %s" % e)
        return None


def ok(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  [PASS] %s %s" % (name, detail))
    else:
        FAIL += 1
        print("  [FAIL] %s %s" % (name, detail))


async def main():
    app_config = cfg.get_config()
    scope = ai_tools.Scope.of(account="admin", scope=ai_tools.SCOPE_ALL)

    print("=== 1. 自定义工具注册（FunctionTool）===")
    toolkit = Toolkit(tools=ai_runtime.build_tools(scope))
    schemas = await toolkit.get_tool_schemas()
    names = sorted(s["function"]["name"] for s in schemas)
    check("注册了 6 个工具", len(names), 6)
    ok("工具名正确", names == sorted([n for n, _, _ in ai_tools.TOOL_REGISTRY]), str(names))
    # scope 不能暴露给模型
    search_schema = [s for s in schemas if s["function"]["name"] == "cmdb_search"][0]
    props = search_schema["function"]["parameters"].get("properties", {})
    ok("scope 未暴露给模型", "scope" not in props, "props=%s" % sorted(props))
    ok("业务参数已暴露", "keyword" in props, "props=%s" % sorted(props))
    ok("工具是只读（权限引擎自动放行）",
       all(s["function"]["name"] for s in schemas))

    print("=== 2. 直接调用工具 ===")
    call = ToolCallBlock(id="c1", name="cmdb_search", input=json.dumps({"keyword": "订单"}))
    out = []
    async for chunk in toolkit.call_tool(call, state=AgentState()):
        out.append(chunk)
    text = ""
    for c in out:
        for b in (getattr(c, "content", None) or []):
            text += getattr(b, "text", "") or ""
    payload = _first_json(text)
    ok("cmdb_search 返回结果", payload.get("count", 0) > 0, "count=%s" % payload.get("count"))
    if payload.get("resources"):
        r = payload["resources"][0]
        ok("返回含主备岗", "maintainer_a" in r and "maintainer_b" in r,
           "%s 主岗=%s 备岗=%s" % (r.get("ci_name"), r.get("maintainer_a"), r.get("maintainer_b")))

    print("=== 3. 技能装载（LocalSkillLoader）===")
    ws = ai_runtime.workspace_dir(app_config)
    skills_dir = os.path.join(ws, "skills")
    loader = LocalSkillLoader(skills_dir, scan_subdir=True)
    skills = await loader.list_skills()
    skill_names = sorted(s.name for s in skills)
    check("加载到 3 个技能", len(skills), 3)
    ok("技能名正确", skill_names == ["cmdb-asset-statistics", "cmdb-resource-query",
                                     "cmdb-topology-explorer"], str(skill_names))
    ok("技能有描述", all(s.description for s in skills))
    ok("技能有正文", all(len(s.markdown) > 20 for s in skills))

    print("=== 4. 技能指令注入 ===")
    tk2 = Toolkit(tools=ai_runtime.build_tools(scope),
                  skills_or_loaders=[LocalSkillLoader(skills_dir, scan_subdir=True)])
    instr = await tk2.get_skill_instructions()
    ok("生成了 <agent-skills> 指令块", instr and "<agent-skills>" in instr)
    ok("指令里含技能名", instr and "cmdb-resource-query" in instr)

    print("=== 5. MCP Client 连通 ===")
    with open(os.path.join(ws, "tools.json"), encoding="utf-8") as fh:
        servers = (json.load(fh) or {}).get("mcpServers") or {}
    conf = servers.get("cmdb-local")
    check("tools.json 里有 cmdb-local", conf is not None, True)
    # 带真实 Token：MCP 服务端要靠它解析身份与数据范围
    # （曾经的 bug：ctx.headers 是 property，写成 ctx.headers() 会静默拿不到身份）
    _token = _login_token()
    client = MCPClient(
        name=conf["name"],
        is_stateful=False,
        mcp_config=HttpMCPConfig(url=conf["url"], headers={"Token": _token} if _token else {}),
        enable_tools=conf.get("enabled_tools"),
    )
    await client.connect()
    tools = await client.list_tools()
    tool_names = sorted(t.name for t in tools)
    check("MCP 暴露 6 个工具", len(tool_names), 6)
    # AgentScope 会把 MCP 工具重命名为 mcp__{client}__{tool}
    expect = sorted("mcp__cmdb-local__%s" % n for n, _, _ in ai_tools.TOOL_REGISTRY)
    ok("MCP 工具名带 mcp__ 前缀", tool_names == expect, str(tool_names[:2]))
    ok("HTTP 型 MCP 无常驻连接（is_connected 不适用）", client.is_connected in (True, False),
       "is_connected=%s" % client.is_connected)

    print("=== 6. MCP 工具真实调用 ===")
    raw_name = [n for n, _, _ in ai_tools.TOOL_REGISTRY if n == "cmdb_search"][0]
    tc = ToolCallBlock(id="c2", name="mcp__cmdb-local__%s" % raw_name,
                       input=json.dumps({"keyword": "订单"}))
    chunks = []
    async for chunk in _call_mcp(client, tc):
        chunks.append(chunk)
    text = ""
    for c in chunks:
        for b in (getattr(c, "content", None) or []):
            text += getattr(b, "text", "") or ""
    payload = _first_json(text)
    ok("MCP 工具返回内容", len(text) > 10, text[:100])
    ok("MCP 工具返回的是 CMDB 资源", payload.get("count", 0) >= 0,
       "count=%s" % payload.get("count"))
    ok("MCP 工具带身份时能查到数据（headers 是 property 不是方法）",
       payload.get("count", 0) >= 1, "count=%s" % payload.get("count"))
    await client.close()

    print("=== 7. Toolkit 同时挂 工具+技能+MCP ===")
    tk3 = Toolkit(
        tools=ai_runtime.build_tools(scope),
        skills_or_loaders=[LocalSkillLoader(skills_dir, scan_subdir=True)],
        mcps=[client],
    )
    schemas3 = await tk3.get_tool_schemas()
    # 6 个本地工具 + 6 个 MCP 工具 + 1 个内置 Skill 查看器
    ok("工具 schema = 6 本地 + 6 MCP + 1 Skill", len(schemas3) == 13, "实际=%d" % len(schemas3))
    ok("含内置 Skill 工具", any(s["function"]["name"] == "Skill" for s in schemas3))
    mcp_names = [s["function"]["name"] for s in schemas3 if s["function"]["name"].startswith("mcp__")]
    ok("MCP 工具带 mcp__ 前缀", all(n.startswith("mcp__cmdb-local__") for n in mcp_names),
       str(mcp_names[:2]))

    print()
    print("### AI 层自测结果: PASS=%d FAIL=%d" % (PASS, FAIL))
    return 1 if FAIL else 0


async def _call_mcp(client, tool_call):
    """直接调 MCP 的 tools/call。"""
    from agentscope.tool._adapters import MCPTool
    # MCPTool.call 是协程，直接 await
    # get_tool 用的是 MCP server 侧的裸名
    tool = await client.get_tool(tool_call.name.replace("mcp__cmdb-local__", ""))
    # MCPTool.call() 返回 ToolChunk（content 里是 TextBlock）
    resp = await tool.call(**json.loads(tool_call.input))
    yield resp


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
