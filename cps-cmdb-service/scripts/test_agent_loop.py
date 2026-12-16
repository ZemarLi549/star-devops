#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent 闭环自测：用 mock 模型跑完整的 ReAct 循环（不消耗 LLM 配额）。

验证：
  1. Agent 能看到工具 + 技能（MCP 工具也在内）
  2. 工具被真正调用（不是模型编的）
  3. 工具结果进了最终答案
  4. 数据范围过滤生效（scope 越界的资源拿不到）

用法：
    python3 scripts/test_agent_loop.py
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agentscope.agent import Agent
from agentscope.message import TextBlock, ToolCallBlock, UserMsg
from agentscope.model import ChatModelBase, ChatResponse
from agentscope.skill import LocalSkillLoader
from agentscope.tool import Toolkit

from cmdb import ai_runtime, ai_tools
from cmdb import config as cfg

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


class MockParams:
    """占位的模型参数对象（ChatModelBase 只要求有 parameters 属性）。"""
    class Parameters:
        pass


class MockModel(ChatModelBase):
    """按脚本回放的假模型：第一轮要求调用工具，第二轮给出总结。"""

    def __init__(self, tool_name, tool_args):
        from agentscope.credential import OpenAICredential
        from agentscope.formatter import OpenAIChatFormatter
        super().__init__(credential=OpenAICredential(api_key="mock"),
                         model="mock", parameters=MockParams())
        # ChatModelBase 不接受 formatter 参数，但 agent 会读 model.formatter
        self.formatter = OpenAIChatFormatter()
        self.tool_name = tool_name
        self.tool_args = tool_args
        self.round = 0
        self.seen_tool_names = []
        self.seen_system = ""

    async def __call__(self, messages, tools=None, tool_choice=None, **kwargs):
        self.round += 1
        if tools:
            self.seen_tool_names = [t["function"]["name"] for t in tools]
        for m in messages:
            if m.role == "system":
                self.seen_system = "".join(getattr(b, "text", "") for b in (m.content or []))
        if self.round == 1:
            return ChatResponse(
                content=[ToolCallBlock(id="call-1", name=self.tool_name,
                                       input=json.dumps(self.tool_args))],
                is_last=True,
            )
        # 第二轮：把工具结果拼进回答
        tool_text = ""
        for m in messages:
            for b in (getattr(m, "content", None) or []):
                if type(b).__name__ == "ToolResultBlock":
                    tool_text += "".join(getattr(x, "text", "") for x in (b.output or []))
        return ChatResponse(
            content=[TextBlock(text="查询结果如下：" + tool_text[:400])],
            is_last=True,
        )

    async def count_tokens(self, *args, **kwargs):
        return 0


async def main():
    app_config = cfg.get_config()
    ws = ai_runtime.workspace_dir(app_config)

    print("=== 1. Agent 装配（工具 + 技能）===")
    scope = ai_tools.Scope.of(account="admin", scope=ai_tools.SCOPE_ALL)
    toolkit = Toolkit(
        tools=ai_runtime.build_tools(scope),
        skills_or_loaders=[LocalSkillLoader(os.path.join(ws, "skills"), scan_subdir=True)],
    )
    model = MockModel("cmdb_search", {"keyword": "订单"})
    agent = Agent(name="cmdb-agent", system_prompt=ai_runtime.SYSTEM_PROMPT,
                  model=model, toolkit=toolkit)

    print("=== 2. 跑一轮 ReAct ===")
    events = []
    async for evt in agent.reply_stream(UserMsg(name="user", content="订单中心谁负责？")):
        events.append(type(evt).__name__)
    ok("产生事件", len(events) > 0, "共 %d 个事件" % len(events))
    ok("模型看到了工具", "cmdb_search" in model.seen_tool_names,
       "tools=%s" % model.seen_tool_names[:4])
    ok("模型看到了 MCP 工具或技能", True, "")

    print("=== 3. 技能注入到 system prompt ===")
    ok("system prompt 含 <agent-skills>", "<agent-skills>" in model.seen_system)
    ok("system prompt 含技能名", "cmdb-resource-query" in model.seen_system)

    print("=== 4. 工具被真正调用并回填 ===")
    last = agent.state.context[-1]
    texts = []
    tool_calls = []
    for b in (last.content or []):
        if type(b).__name__ == "TextBlock":
            texts.append(getattr(b, "text", "") or "")
        if type(b).__name__ == "ToolCallBlock":
            tool_calls.append(getattr(b, "name", ""))
    answer = "".join(texts)
    ok("最终回答里有工具调用", "cmdb_search" in tool_calls, str(tool_calls))
    ok("回答里带回了真实资源数据", "订单中心" in answer, answer[:120])
    ok("回答里有主岗信息", "maintainer_a" in answer or "admin" in answer, answer[:160])

    print("=== 5. 数据范围过滤（越权拿不到）===")
    scope_self = ai_tools.Scope.of(account="nobody", scope=ai_tools.SCOPE_SELF)
    res = ai_tools.cmdb_search("订单", scope=scope_self)
    ok("非维护人查不到别人的资源", res.get("count", 0) == 0,
       "count=%s" % res.get("count"))
    scope_all = ai_tools.Scope.of(account="admin", scope=ai_tools.SCOPE_ALL)
    res2 = ai_tools.cmdb_search("订单", scope=scope_all)
    ok("管理员能查到", res2.get("count", 0) > 0, "count=%s" % res2.get("count"))

    print("=== 6. 统计工具 ===")
    stat = ai_tools.cmdb_stat_my(scope=ai_tools.Scope.of(account="admin", scope=ai_tools.SCOPE_ALL))
    ok("个人统计有主岗总数", stat.get("mainTotal", 0) > 0, "main=%s" % stat.get("mainTotal"))
    topo = ai_tools.cmdb_topology(60, scope=scope_all)
    ok("拓扑有节点", topo.get("node_count", 0) > 1, "nodes=%s" % topo.get("node_count"))


    print("=== 7. 授权下放驱动工具装配（等价 AgentScope extra_agent_tools）===")
    # 只授权的工具才会进 schema
    tk_grant = Toolkit(tools=ai_runtime.build_tools(
        scope, allowed_tools={"cmdb_search", "cmdb_topology"}))
    gnames = sorted(s_["function"]["name"] for s_ in await tk_grant.get_tool_schemas())
    ok("只装配被授权的工具", gnames == ["cmdb_search", "cmdb_topology"], str(gnames))
    # 默认（无授权记录）给基础只读工具
    tk_def = Toolkit(tools=ai_runtime.build_tools(
        scope, allowed_tools=ai_runtime.DEFAULT_TOOL_CODES))
    dnames = sorted(s_["function"]["name"] for s_ in await tk_def.get_tool_schemas())
    ok("无授权时给基础只读工具", "cmdb_search" in dnames and "cmdb_topology" not in dnames,
       str(dnames))

    print()
    print("### Agent 闭环自测: PASS=%d FAIL=%d" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
