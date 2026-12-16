# -*- coding: utf-8 -*-
"""长期记忆（ReMe）。

ReMe 是文件型 Markdown 记忆中间件，官方集成点是
``agentscope.middleware.ReMeMiddleware``：

    ReMeMiddleware(workspace_dir=...)  ->  挂在 Agent 的 middlewares 上

**每个用户一个记忆目录**，这样多用户之间不会串味；
三台机器部署时这个目录必须挂**共享存储**（NFS），否则 A 实例写的记忆 B 实例读不到。

ReMe 没装 / 初始化失败时**降级为不启用记忆**，不影响主链路。
"""
import os

try:
    from agentscope.middleware import ReMeMiddleware
    REME_AVAILABLE = True
except Exception as _e:  # pragma: no cover
    ReMeMiddleware = None
    REME_AVAILABLE = False
    REME_IMPORT_ERROR = str(_e)


def memory_root(app_config):
    """记忆根目录（每用户一个子目录）。"""
    base = (app_config.get("ai", {}) or {}).get("memory-dir") or ""
    if not base.strip():
        base = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "workspace", "memory")
    os.makedirs(base, exist_ok=True)
    return base


def build_memory_middleware(app_config, user_id=None, chat_model=None, embedding_model=None):
    """给某个用户造一个 ReMe 中间件；不可用时返回 None（表示不启用记忆）。"""
    if not REME_AVAILABLE:
        return None
    uid = user_id or "anonymous"
    # 用户 id 要能安全做目录名
    safe = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in str(uid))[:64]
    workspace_dir = os.path.join(memory_root(app_config), safe)
    os.makedirs(workspace_dir, exist_ok=True)
    try:
        kwargs = {}
        if chat_model is not None:
            kwargs["parameters"] = _params(chat_model, embedding_model)
        return ReMeMiddleware(workspace_dir=workspace_dir, **kwargs)
    except Exception as e:  # pragma: no cover
        print("ReMe 中间件创建失败（降级为不启用记忆）: %s" % e)
        return None


def _params(chat_model, embedding_model=None):
    """ReMe 的 Parameters：给它 LLM（可选给 embedding，有向量库才有混合检索）。"""
    try:
        from reme import Parameters
    except Exception:
        return None
    try:
        if embedding_model is not None:
            return Parameters(chat_model=chat_model, embedding_model=embedding_model)
        return Parameters(chat_model=chat_model)
    except Exception as e:  # pragma: no cover
        print("ReMe Parameters 构造失败: %s" % e)
        return None
