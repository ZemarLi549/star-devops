# -*- coding: utf-8 -*-
"""AI 底座的数据访问层。

两处数据源：
  1. AI 能力库（MySQL cmdb_ai）—— 技能 / MCP / 插件 / 授权下放
  2. CMDB 资源域（HTTP）—— 数据范围（部门）与领域知识
     底座不直接连资源库，跨域的东西一律走 CMDB 的接口。
"""
import json
import threading
import urllib.error
import urllib.request

_CONN_CACHE = threading.local()


def get_conn(app_config):
    """AI 能力库连接（MySQL）。同一线程内复用。"""
    ds = app_config.get("ai-datasource") or {}
    if not ds:
        raise RuntimeError("缺少 ai-datasource 配置")
    key = ("mysql", ds.get("host"), ds.get("database"))
    cache = getattr(_CONN_CACHE, "conns", None)
    if cache is None:
        cache = _CONN_CACHE.conns = {}
    conn = cache.get(key)
    if conn is not None:
        return conn
    dialect = (ds.get("dialect") or "postgres").lower()
    if dialect in ("postgres", "postgresql", "pg"):
        import psycopg2
        conn = psycopg2.connect(host=ds["host"], port=int(ds.get("port", 5432)),
                                 user=ds["username"], password=ds["password"],
                                 dbname=ds["database"], connect_timeout=10)
        conn.autocommit = True
    else:
        import pymysql
        conn = pymysql.connect(host=ds["host"], port=int(ds.get("port", 3306)),
                               user=ds["username"], password=ds["password"],
                               database=ds["database"], charset="utf8mb4",
                               cursorclass=pymysql.cursors.DictCursor,
                               autocommit=True)
    cache[key] = conn
    return conn


def _is_pg(conn):
    return (conn.__class__.__module__ or "").startswith("psycopg2")


def get_platform_conn(app_config):
    """平台 RBAC 库连接（aiops_resource）。

    接口级授权要查 auth_user / auth_role / auth_menu / auth_menu_resource，
    这些表在**平台库**里，不在 AI 能力库（cmdb_ai）里，所以要单独一条连接。
    """
    ds = app_config.get("platform-datasource") or {}
    if not ds:
        raise RuntimeError("缺少 platform-datasource 配置")
    key = ("platform", ds.get("host"), ds.get("database"))
    cache = getattr(_CONN_CACHE, "conns", None)
    if cache is None:
        cache = _CONN_CACHE.conns = {}
    conn = cache.get(key)
    if conn is not None:
        return conn
    dialect = (ds.get("dialect") or "postgres").lower()
    if dialect in ("postgres", "postgresql", "pg"):
        import psycopg2
        conn = psycopg2.connect(host=ds["host"], port=int(ds.get("port", 5432)),
                                 user=ds["username"], password=ds["password"],
                                 dbname=ds["database"], connect_timeout=10)
        conn.autocommit = True
    else:
        import pymysql
        conn = pymysql.connect(host=ds["host"], port=int(ds.get("port", 3306)),
                               user=ds["username"], password=ds["password"],
                               database=ds["database"], charset="utf8mb4",
                               cursorclass=pymysql.cursors.DictCursor,
                               autocommit=True)
    cache[key] = conn
    return conn


def _rows(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        if _is_pg(conn):
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
        return list(cur.fetchall())


def _execute(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        conn.commit()


def _read_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if hasattr(value, "read"):
        try:
            value = value.read()
        except Exception:
            return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "ignore")
    return str(value)


def _parse_json(value):
    if not value:
        return {}
    if isinstance(value, (dict, list)):
        return value
    if hasattr(value, "read"):
        try:
            value = value.read()
        except Exception:
            return {}
    if isinstance(value, bytes):
        value = value.decode("utf-8", "ignore")
    try:
        return json.loads(value)
    except Exception:
        return {}


# ------------------------------------------------------------------ 跨域调用

def _cmdb_get(app_config, path, token=None, params=None):
    """调 CMDB 资源域的 GET 接口。"""
    base = (app_config.get("cmdb", {}) or {}).get("base-url", "")
    if not base:
        raise RuntimeError("未配置 cmdb.base-url")
    url = base.rstrip("/") + path
    if params:
        from urllib.parse import urlencode
        url += "?" + urlencode(params)
    req = urllib.request.Request(url, method="GET")
    if token:
        req.add_header("Token", token)
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if body.get("code") not in (200, None):
        raise RuntimeError(body.get("message") or "CMDB 接口返回失败")
    return body.get("data")


def fetch_scope(app_config, account, token=None):
    """向 CMDB 域要「这个账号的数据范围与可用工具」。

    部门归属是平台/CMDB 域的语义，底座不自己算 —— 跨域一律走对方接口。
    返回 {"scope": ..., "dept_paths": [...], "allowed_tools": [...] | None}
    """
    return _cmdb_get(app_config, "/api/cmdb/scope", token=token,
                      params={"account": account}) or {}


def fetch_domain_knowledge(app_config, token=None):
    """向 CMDB 域要领域知识（资源类型 / 关系类型），用于生成工作区的 KNOWLEDGE.md。"""
    return _cmdb_get(app_config, "/api/cmdb/domain-knowledge", token=token) or {}


def user_id_by_account(app_config, account):
    """账号名 → 数字 user_id（查平台 RBAC 库）。"""
    conn = get_platform_conn(app_config)
    rows = _rows(conn, "SELECT user_id FROM auth_user WHERE account = %s", [account])
    return rows[0]["user_id"] if rows else None


def account_by_user_id(app_config, user_id):
    """数字 user_id → 账号名（查平台 RBAC 库，不做鉴权）。"""
    conn = get_platform_conn(app_config)
    rows = _rows(conn, "SELECT account FROM auth_user WHERE user_id = %s", [user_id])
    return rows[0]["account"] if rows else None


def resolve_account(app_config, token):
    """用 Token 换账号（找 auth-all）。—— 已不用于鉴权，仅保留给旧调用方。"""
    base = (app_config.get("auth", {}) or {}).get("base-url", "")
    if not base or not token:
        return None
    try:
        req = urllib.request.Request(base.rstrip("/") + "/auth/userBaseInfo",
                                     headers={"Token": token})
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return (body.get("data") or {}).get("account")
    except Exception:
        return None
