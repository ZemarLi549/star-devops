# -*- coding: utf-8 -*-
"""CMDB MCP Server。

把 CMDB 查询能力以标准 MCP 协议暴露出去（streamable-http），供：
  - AgentScope 的 MCPClient 挂进 Toolkit
  - 其它 MCP 客户端（如 Claude Code / Cursor）直接接入

安全口径：每个工具调用都会从 MCP 请求头里取调用者身份，
解析不出身份时按**最小权限**处理（只看得到配置里的默认账号名下资源）。
"""
import json
import os
import threading

from cmdb import ai_tools
from cmdb import repository as repo

try:
    from mcp.server.mcpserver import Context, MCPServer
    from mcp_types import ToolAnnotations
    MCP_AVAILABLE = True
except Exception as _e:  # pragma: no cover
    MCP_AVAILABLE = False
    MCP_IMPORT_ERROR = str(_e)

_server = None
_thread = None


def _resolve_account(headers):
    """从请求头里解析平台账号。

    两种方式：
      - Token / Authorization：平台的 JWT（网页对话走这条）
      - X-User-ID：直接给账号名（框架侧的 Agent 运行时没有 JWT，
        它只有 user_id，所以由平台在装配 MCP 客户端时带上这个头）
    """
    if not headers:
        return None
    direct = headers.get("X-User-ID") or headers.get("x-user-id")
    if direct:
        return direct
    token = headers.get("Token") or headers.get("token") or headers.get("Authorization")
    if not token:
        return None
    try:
        from cmdb.service import resolve_account_by_token
        return resolve_account_by_token(token)
    except Exception:
        return None


def _scope_from_context(ctx):
    """按 MCP 请求头里的身份算出数据范围。

    注意：`ctx.headers` 在 mcp 2.3 里是 **property**，不是方法 ——
    写成 `ctx.headers()` 会抛 TypeError 被吞掉，表现为「所有 MCP 工具都查不到数据」
    （身份解析不出来 -> 落到最小权限 -> 1=0）。

    身份解析出来后走与网页对话同一套 build_scope：
    部门 -> dept_sub 范围，授权下放 -> 可用工具集合。
    """
    headers = None
    try:
        headers = ctx.headers          # property，不是 ctx.headers()
    except Exception:
        headers = None
    account = _resolve_account(headers)
    if not account:
        # 解析不出身份 -> 最小权限
        return ai_tools.Scope.of(account=None, scope=ai_tools.SCOPE_SELF)
    try:
        from cmdb import config as cfg
        from cmdb import service
        scope = service.build_scope(cfg.get_config(), account)
        return scope
    except Exception as e:
        print("MCP 数据范围解析失败，退回最小权限: %s" % e)
        return ai_tools.Scope.of(account=account, scope=ai_tools.SCOPE_SELF)


def build_server(app_config):
    """构造带全部 CMDB 工具的 MCPServer。"""
    server = MCPServer(name="cmdb", instructions=(
        "CMDB 资源查询服务。可检索资源、查主备岗维护人、查资源拓扑、"
        "统计个人与部门的资源分布。所有返回都受调用者数据范围限制。"))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="按名称 / 编码 / IP 检索 CMDB 资源，返回资源清单与主备岗")
    def cmdb_search(ctx: Context, keyword: str) -> str:
        return _dump(_guard(ai_tools.cmdb_search, keyword, scope=_scope_from_context(ctx)))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="查询指定资源的主岗(maintainer_a)与备岗(maintainer_b)维护人")
    def cmdb_get_maintainer(ctx: Context, name: str = "", ci_id: int = 0) -> str:
        return _dump(_guard(ai_tools.cmdb_get_maintainer, name or None, ci_id or None,
                                                scope=_scope_from_context(ctx)))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="查询资源的上下游拓扑（应用→数据库/中间件→虚拟机→物理机）")
    def cmdb_topology(ctx: Context, ci_id: int) -> str:
        return _dump(_guard(ai_tools.cmdb_topology, ci_id, scope=_scope_from_context(ctx)))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="查询整个应用的拓扑（应用→数据库/中间件/负载均衡→虚拟机→物理机），按应用名称或应用 id")
    def cmdb_app_topology(ctx: Context, app_name: str = "", ci_id: int = 0) -> str:
        return _dump(_guard(ai_tools.cmdb_app_topology, app_name or None,
                                               ci_id or None,
                                               scope=_scope_from_context(ctx)))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="统计当前用户主责与备岗的资源数量（按资源类型）")
    def cmdb_stat_my(ctx: Context) -> str:
        return _dump(_guard(ai_tools.cmdb_stat_my, scope=_scope_from_context(ctx)))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="统计部门（含子部门）的资源分布")
    def cmdb_stat_dept(ctx: Context, dept_name: str = "") -> str:
        return _dump(_guard(ai_tools.cmdb_stat_dept, dept_name or None, scope=_scope_from_context(ctx)))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True), description="列出资源，可按资源类型编码过滤（APP/DB/MIDDLE/VM/PHYSICAL/LB）")
    def cmdb_list_resources(ctx: Context, type_code: str = "", limit: int = 50) -> str:
        return _dump(_guard(ai_tools.cmdb_list_resources, type_code or None,
                                               scope=_scope_from_context(ctx), limit=limit))

    return server


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, default=str)


def _guard(fn, *args, **kwargs):
    """工具调用的兜底：把真实异常打出来（MCP 框架会把异常包成 ToolError，
    日志里只看到 "Error executing tool"，看不到根因）。"""
    import traceback
    try:
        return fn(*args, **kwargs)
    except Exception:
        print("[mcp] 工具 %s 调用失败:" % getattr(fn, "__name__", fn))
        traceback.print_exc()
        raise


def start(app_config):
    """在后台线程里启动 MCP Server（streamable-http）。"""
    global _server, _thread
    if not MCP_AVAILABLE:
        return None
    ai = app_config.get("ai", {})
    port = int(ai.get("mcp-port", 9071))
    host = ai.get("mcp-host", "127.0.0.1")
    _server = build_server(app_config)

    def run():
        try:
            _server.run(transport="streamable-http", host=host, port=port)
        except Exception as e:  # pragma: no cover
            print("MCP Server 异常退出: %s" % e)

    _thread = threading.Thread(target=run, name="cmdb-mcp", daemon=True)
    _thread.start()
    return _server
