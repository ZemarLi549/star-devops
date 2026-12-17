# -*- coding: utf-8 -*-
"""AgentScope 应用框架（app）服务 —— AI 平台的运行时。

用框架自带的 `AsyncSQLAlchemyStorage` 存运行时实体
（agents / sessions / messages / mcps / skills / credentials ...），存在 MySQL `cmdb_ai`。

**三处关键配置**（多实例高可用的前提）：

1. **消息总线**：`RedisMessageBus` 替掉 `InMemoryMessageBus` ——
   否则跨实例的后台任务/通道消息投递不出去。单机也用 Redis（配置一样，避免二次改造）。
2. **工作区**：挂在**共享存储**上（本地开发同一个目录，生产挂 NFS），
   技能 / MCP 配置 / ReMe 记忆三台机器要看到同一份。
3. **授权下放**：`extra_agent_tools` 工厂按 `cmdb_ai_grant` 裁剪工具 ——
   未授权的工具连 schema 都不进模型。

**为什么单独一个 ASGI 应用而不是塞进 Tornado**：
`create_app()` 返回 FastAPI（ASGI），用 WSGI 桥接会毁掉 /chat 的 SSE 流式响应；
所以 Tornado 负责平台的 HTTP 接口，AgentScope app 负责运行时状态，
同一个进程的两个线程，各跑各的事件循环。
"""
import asyncio
import os
import threading

from agentscope.app import create_app
from agentscope.app.message_bus import InMemoryMessageBus
from agentscope.app.storage import AsyncSQLAlchemyStorage
from agentscope.app.workspace_manager import IsolationPolicy, LocalWorkspaceManager

from ai_platform import config as cfg
from ai_platform import repository as repo
from ai_platform import runtime
from ai_platform import workspace as ws_mod

# 允许以 stdio 方式注册的 MCP 命令白名单（生产必须显式限定，
# None/空 = 允许任意命令以服务用户身份执行）
ALLOWED_STDIO_COMMANDS = ["python3", "uvx"]


def _message_bus(app_config):
    """消息总线：有多实例就上 Redis，单机退回内存实现。"""
    redis_cfg = app_config.get("redis") or {}
    if redis_cfg.get("enabled") and redis_cfg.get("host"):
        try:
            from agentscope.app.message_bus import RedisMessageBus
            bus = RedisMessageBus(
                host=redis_cfg["host"],
                port=int(redis_cfg.get("port", 6379)),
                db=int(redis_cfg.get("database", 0)),
                password=redis_cfg.get("password") or None,
            )
            print("消息总线: Redis(%s:%s)" % (redis_cfg["host"], redis_cfg.get("port", 6379)))
            return bus
        except Exception as e:
            print("RedisMessageBus 初始化失败，退回内存总线（多实例会丢跨实例消息）: %s" % e)
    print("消息总线: InMemory（单机）")
    return InMemoryMessageBus()


async def extra_agent_tools(user_id, agent_id, session_id):
    """AgentScope 的 AgentToolFactory 扩展点。

    官方用法：*"(user_id, agent_id, session_id) -> awaitable of list[ToolBase]"*，
    适合「工具可用性取决于调用者」的场景。

    这里按授权下放（`cmdb_ai_grant`）算出该用户可用的工具，
    **未授权的工具连 schema 都不进模型**，模型想调也调不到。
    """
    app_config = cfg.get_config()
    try:
        allowed = runtime.resolve_allowed(app_config, user_id)
        toolkit, info = await runtime.build_toolkit(
            app_config, token=None,
            allowed_tools=allowed.get("tools"),
            allowed_skills=allowed.get("skills"),
            account=user_id,          # 框架侧没有 JWT，用账号名做身份
        )
        print("[extra_agent_tools] user=%s 授权=%s 装配=%s" % (
            user_id,
            "全部" if allowed.get("tools") is None else sorted(allowed.get("tools") or []),
            info.get("mcp")))
        # AgentScope 2.0.13 的 Toolkit 没有 get_tools()，工具按「组」组织：
        # 第 0 组是 basic，MCP/技能/普通工具都在里面。
        # （早前这里调 toolkit.get_tools() 会抛 AttributeError，
        #   结果 extra_agent_tools 一直返回空列表 —— 模型看不到任何 CMDB 工具，
        #   只能说「工具组都被停用了」。）
        tools = []
        for group in getattr(toolkit, "tool_groups", None) or []:
            tools.extend(getattr(group, "tools", None) or [])
        if not tools and hasattr(toolkit, "get_tools"):
            tools = list(await toolkit.get_tools())
        return tools
    except Exception as e:
        print("构建工具失败: %s" % e)
        return []


def _channel_types(app_config):
    """按配置挑出要注册的频道类型（AgentScope 内置：飞书 / 钉钉 / Discord）。"""
    cfg = (app_config.get("channels") or {})
    if cfg.get("enabled") is False:
        return None
    wanted = cfg.get("types") or ["feishu", "dingtalk", "discord"]
    available = {}
    try:
        from agentscope.app.channel import (
            DingTalkChannel,
            DiscordChannel,
            FeishuChannel,
        )

        available = {
            "feishu": FeishuChannel,
            "dingtalk": DingTalkChannel,
            "discord": DiscordChannel,
        }
    except Exception as e:
        print("频道类型不可用（不影响其它功能）: %s" % e)
        return None
    out = [available[k] for k in wanted if k in available]
    if out:
        print("已注册频道类型：%s" % ", ".join(sorted(wanted)))
    return out or None


def build_app(app_config):
    """构造 AgentScope FastAPI 应用。"""
    ai_ds = app_config.get("ai-datasource") or {}
    if not ai_ds:
        raise RuntimeError("缺少 ai-datasource 配置，无法使用 AsyncSQLAlchemyStorage")

    # PostgreSQL 异步驱动用 psycopg3（SQLAlchemy 的 postgresql+psycopg://）
    url = "postgresql+psycopg://%s:%s@%s:%s/%s" % (
        ai_ds["username"], ai_ds["password"], ai_ds["host"], ai_ds["port"], ai_ds["database"])
    storage = AsyncSQLAlchemyStorage(url, create_tables=True, auto_migrate=False)

    ws_dir = ws_mod.workspace_dir(app_config)
    skills_dir = os.path.join(ws_dir, "skills")
    os.makedirs(skills_dir, exist_ok=True)

    # skill_paths 要的是**每个技能目录**（含 SKILL.md），
    # 传父目录的话框架校验不到 SKILL.md，工作区里就没有技能。
    skill_paths = []
    if os.path.isdir(skills_dir) and os.environ.get("CMDB_NO_SKILL_PATHS") != "1":
        for name in sorted(os.listdir(skills_dir)):
            d = os.path.join(skills_dir, name)
            if os.path.isfile(os.path.join(d, "SKILL.md")):
                skill_paths.append(d)

    workspace_manager = LocalWorkspaceManager(
        basedir=os.path.join(ws_dir, "agents"),
        isolation=IsolationPolicy.PER_USER,
        skill_paths=skill_paths,
    )

    # 知识库管理器：每个知识库对应 ES 里的一个 dense_vector 索引。
    # 不配的话 AgentScope app 的 /knowledge_bases 一律 503（前端只能显示"暂不可用"）。
    knowledge_base_manager = None
    es_cfg = app_config.get("elasticsearch") or {}
    if es_cfg.get("enabled"):
        try:
            from agentscope.rag import ElasticsearchStore
            from agentscope.app.rag.knowledge_base_manager import (
                CollectionPerKbManager,
            )

            hosts = es_cfg.get("base-url") or es_cfg.get("url") or "http://127.0.0.1:9200"
            client_kwargs = {}
            user, pwd = es_cfg.get("username"), es_cfg.get("password")
            if user and pwd:
                client_kwargs["basic_auth"] = (user, pwd)
            vector_store = ElasticsearchStore(hosts=hosts, client_kwargs=client_kwargs)
            knowledge_base_manager = CollectionPerKbManager(
                storage=storage,
                vector_store=vector_store,
            )
            print("知识库已启用（向量库：%s）" % hosts)
        except Exception as e:
            print("知识库启用失败（不影响主服务）: %s" % e)

    # 频道类型（飞书 / 钉钉 / Discord）：
    # create_app 的 channels 默认是 None —— **一个频道类型都不注册**，
    # 于是 /channels/types 返回 []，前端「添加频道」那块就没有可点的卡片，
    # 看起来像"按钮坏了"。这里按配置把内置频道类型注册上。
    channels = _channel_types(app_config)

    app = create_app(
        storage=storage,
        message_bus=_message_bus(app_config),
        workspace_manager=workspace_manager,
        extra_agent_tools=extra_agent_tools,
        allowed_stdio_commands=ALLOWED_STDIO_COMMANDS,
        knowledge_base_manager=knowledge_base_manager,
        channels=channels,
        title="AI 能力平台",
    )

    # 跨域：官方 Web UI（agentscope examples/web_ui）跑在独立端口，
    # 直接调本服务的 /agent /sessions /chat 等接口，没有 CORS 会被浏览器拦掉。
    _add_cors(app, app_config)
    print("AgentScope app 已装配：storage=%s(%s) workspace=%s bus=%s" % (
        ai_ds.get("dialect", "postgres"), ai_ds["database"], ws_dir,
        "redis" if (app_config.get("redis") or {}).get("enabled") else "memory"))
    return app


def _add_cors(app, app_config):
    """允许官方 WebUI（独立端口）直连本应用。"""
    origins = (app_config.get("ai", {}) or {}).get("cors-origins") or []
    if not origins:
        return
    try:
        from starlette.middleware.cors import CORSMiddleware
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(origins),
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        print("CORS 已开启: %s" % origins)
    except Exception as e:
        print("CORS 开启失败（不影响主服务）: %s" % e)


def start_agent_app(app_config, host="127.0.0.1", port=8001):
    """把 AgentScope app 起在后台线程（独立事件循环）。"""
    app = build_app(app_config)

    def run():
        try:
            import uvicorn
            uvicorn.run(app, host=host, port=port, log_level="warning")
        except Exception as e:  # pragma: no cover
            print("AgentScope app 异常退出: %s" % e)

    t = threading.Thread(target=run, name="agentscope-app", daemon=True)
    t.start()
    print("AgentScope app 监听 http://%s:%s" % (host, port))
    return app
