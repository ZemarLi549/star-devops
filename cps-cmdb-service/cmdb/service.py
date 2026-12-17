# -*- coding: utf-8 -*-
"""CMDB 智能查询服务（应用系统 / 数据库 / 中间件 / 虚拟机 / 物理机）。

沿用 cps-ai-productivity-service 的工程惯例：Tornado + YAML 配置 + /healthz。
"""
import json
import os
import re
from datetime import date, datetime

import tornado.ioloop
import tornado.web
from tornado.httpclient import AsyncHTTPClient, HTTPRequest

from cmdb import config as cfg
from cmdb import repository as repo

# ------------------------------------------------------------------ 工具


def _json_default(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat(sep=" ") if isinstance(obj, datetime) else obj.isoformat()
    return str(obj)


def write_json(handler, code=200, message="success", data=None):
    handler.set_status(200)
    handler.set_header("Content-Type", "application/json; charset=utf-8")
    handler.write(json.dumps(
        {"code": code, "message": message, "data": data},
        ensure_ascii=False, default=_json_default))


def write_error(handler, message, code=500):
    write_json(handler, code=code, message=message, data=None)


class BaseHandler(tornado.web.RequestHandler):
    """所有接口的基类：统一鉴权（向 auth-all 校验 token）与响应格式。"""

    def initialize(self, **kwargs):
        self.app_config = cfg.get_config()

    def set_default_headers(self):
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Token, Workspace-Id, Content-Type")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")

    def options(self):
        self.set_status(204)
        self.finish()

    def get_json_body(self):
        """解析 JSON 请求体。"""
        try:
            body = json.loads(self.request.body.decode("utf-8"))
            return body if isinstance(body, dict) else None
        except Exception:
            return None

    # -- 鉴权 ---------------------------------------------------------
    async def current_account(self):
        """解析调用者身份。

        token 交给 auth-all 校验；这里只取账号用于「个人资源统计」的口径。
        """
        token = self.request.headers.get("Token") or self.request.headers.get("token")
        if not token:
            return None
        cached = self.settings.get("identity_cache", {}).get(token)
        if cached:
            return cached
        account = await self.fetch_account(token)
        if account:
            self.settings.setdefault("identity_cache", {})[token] = account
        return account

    async def fetch_account(self, token):
        auth_base = self.app_config.get("auth", {}).get("base-url", "")
        if not auth_base:
            return None
        url = auth_base.rstrip("/") + "/auth/userBaseInfo"
        req = HTTPRequest(url, method="GET", headers={"Token": token}, connect_timeout=3,
                          request_timeout=5)
        try:
            resp = await AsyncHTTPClient().fetch(req)
            body = json.loads(resp.body.decode("utf-8"))
            return (body.get("data") or {}).get("account")
        except Exception:
            return None

    async def require_account(self):
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return None
        return account

    async def require_scope(self):
        """要求登录，并算出这个账号的数据范围。

        子应用的接口**必须**过这一关：
        token 无效/过期 -> 401（前端据此跳登录）；
        有效 -> 返回 scope，查询按范围收敛（部门/本人主备岗）。
        """
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return None
        token = self.request.headers.get("Token") or self.request.headers.get("token")
        return build_scope(self.app_config, account, token)


# ------------------------------------------------------------------ 接口


class HealthHandler(BaseHandler):
    def get(self):
        write_json(self, data={"status": "ok", "service": "cps-cmdb-service"})


class CiTypeHandler(BaseHandler):
    """资源类型列表。"""

    async def get(self):
        if not await self.require_account():
            return
        write_json(self, data=repo.list_ci_types(repo.get_lake_conn(self.app_config)))


class DeptTreeHandler(BaseHandler):
    """部门树（带路径）。"""

    async def get(self):
        if not await self.require_account():
            return
        conn = repo.get_lake_conn(self.app_config)
        write_json(self, data=repo.list_dept_tree(conn))


class CiListHandler(BaseHandler):
    """资源列表，支持按类型 / 部门 / 关键字 / 维护人过滤与分页。"""

    async def get(self):
        scope = await self.require_scope()
        if scope is None:
            return
        conn = repo.get_lake_conn(self.app_config)
        type_code = self.get_argument("typeCode", None)
        dept_id = self.get_argument("deptId", None)
        keyword = self.get_argument("keyword", None)
        maintainer = self.get_argument("maintainer", None)
        page_no = int(self.get_argument("pageNo", 1))
        page_size = int(self.get_argument("pageSize", 20))
        write_json(self, data=repo.list_ci(conn, type_code, dept_id, keyword, maintainer,
                                           page_no, page_size, scope=scope))


class CiDetailHandler(BaseHandler):
    """资源详情 + 上下游关系。

    两种入参都支持：/api/cmdb/ci/{ciId} 与 /api/cmdb/ci/detail?ciId=xxx
    """

    async def get(self, ci_id=None):
        scope = await self.require_scope()
        if scope is None:
            return
        conn = repo.get_lake_conn(self.app_config)
        if ci_id is None:
            ci_id = self.get_argument("ciId", None)
        if ci_id is None:
            write_error(self, "缺少资源 id", code=400)
            return
        detail = repo.get_ci_detail(conn, int(ci_id), scope=scope)
        if not detail:
            write_error(self, "资源不存在", code=404)
            return
        write_json(self, data=detail)


class CiRelationHandler(BaseHandler):
    """某个资源直接关联的资源（应用下钻用）。"""

    async def get(self, ci_id):
        scope = await self.require_scope()
        if scope is None:
            return
        conn = repo.get_lake_conn(self.app_config)
        write_json(self, data=repo.list_relations(conn, int(ci_id)))


class TopoHandler(BaseHandler):
    """资源拓扑图：节点 + 边，供前端 ECharts graph 渲染。"""

    async def get(self, ci_id):
        scope = await self.require_scope()
        if scope is None:
            return
        conn = repo.get_lake_conn(self.app_config)
        template_id = self.get_argument("templateId", None)
        write_json(self, data=repo.build_topo(conn, int(ci_id), template_id))


class AppTopoHandler(BaseHandler):
    """整个应用的拓扑：应用牵出的全部资源与关系（一次拉齐）。

    与 TopoHandler 的区别是不按固定层级截断 —— 应用 → 数据库/中间件/负载均衡
    → 虚拟机 → 物理机 完整一张图，前端按 layer 分列渲染。
    """

    def get(self):
        conn = repo.get_lake_conn(self.app_config)
        ci_id = self.get_argument("ciId", None)
        if not ci_id:
            write_error(self, "缺少应用 id", code=400)
            return
        write_json(self, data=repo.build_app_topo(conn, int(ci_id)))


class StatMyHandler(BaseHandler):
    """个人资源统计：主岗 / 备岗。"""

    async def get(self):
        account = await self.require_account()
        if not account:
            return
        conn = repo.get_lake_conn(self.app_config)
        write_json(self, data=repo.stat_my(conn, account))


class StatDeptHandler(BaseHandler):
    """部门资源统计：按部门路径聚合（含子部门）。"""

    async def get(self):
        scope = await self.require_scope()
        if scope is None:
            return
        conn = repo.get_lake_conn(self.app_config)
        dept_id = self.get_argument("deptId", None)
        write_json(self, data=repo.stat_dept(conn, int(dept_id) if dept_id else None, scope=scope))


class SearchHandler(BaseHandler):
    """全局资源检索。"""

    async def get(self):
        scope = await self.require_scope()
        if scope is None:
            return
        conn = repo.get_lake_conn(self.app_config)
        keyword = self.get_argument("keyword", "")
        write_json(self, data=repo.search_ci(conn, keyword, scope=scope))


# ------------------------------------------------------------------ 跨域只读接口

class ScopeHandler(BaseHandler):
    """某个账号的数据范围与可用工具（给 AI 底座用）。

    部门归属、授权命中都在这里判定 —— CMDB 域是这些语义的 owner，
    别的服务（AI 底座）一律通过这个接口拿，不自己算。
    """

    async def get(self):
        account = self.get_argument("account", "") or await self.current_account()
        if not account:
            write_error(self, "缺少 account", code=400)
            return
        token = self.request.headers.get("Token") or self.request.headers.get("token")
        scope = build_scope(self.app_config, account, token)
        write_json(self, data={
            "account": account,
            "scope": scope.scope,
            "dept_paths": scope.dept_paths,
            "allowed_tools": getattr(scope, "allowed_tools", None),
        })


class DomainKnowledgeHandler(BaseHandler):
    """领域知识（资源类型 / 关系类型），给 AI 底座生成工作区的 KNOWLEDGE.md。"""

    async def get(self):
        conn = repo.get_conn(self.app_config)
        types = repo._rows(conn, "SELECT type_code, type_name FROM cmdb_ci_type "
                                 "ORDER BY sort_num", [])
        rels = repo._rows(conn, "SELECT rel_code, rel_name FROM cmdb_rel_type "
                                "ORDER BY sort_num", [])
        write_json(self, data={"types": types, "relations": rels})


# ------------------------------------------------------------------ 辅助

def resolve_account_by_token(token):
    """外部（MCP Server）用 token 换账号。"""
    import urllib.request
    base = cfg.get_config().get("auth", {}).get("base-url", "")
    if not base or not token:
        return None
    req = urllib.request.Request(base.rstrip("/") + "/auth/userBaseInfo",
                                 headers={"Token": token})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return (body.get("data") or {}).get("account")
    except Exception:
        return None


def build_scope(app_config, account, token=None):
    """按账号算出数据范围与可用工具集合。

    数据范围（与网页大盘口径一致）：
      - 管理员角色 -> 全部
      - 有部门     -> 本部门及子部门
      - 普通用户   -> 只看自己主责/备岗

    可用工具（等价于 AgentScope 的 extra_agent_tools 工厂）：
      - 超管             -> 全部工具
      - 有授权下放记录   -> 只装配被授权的工具（未授权的工具连 schema 都不进模型）
      - 完全没有授权记录 -> 装配默认的只读基础工具
    """
    from cmdb import ai_runtime, ai_tools
    dept_paths = []
    dept_ids = []
    scope = ai_tools.SCOPE_SELF
    allowed = None
    try:
        conn = repo.get_conn(app_config)
        uid = _user_id(app_config, account)
        roles = repo._rows(conn, "SELECT r.role_id, r.role_name, r.issuperadmin FROM sys_user_role ur "
                                 "JOIN sys_role r ON r.role_id = ur.role_id "
                                 "WHERE ur.user_id = %s", [uid])
        for r in roles:
            if int(r.get("issuperadmin") or 0) == 1:
                result = ai_tools.Scope.of(account=account, scope=ai_tools.SCOPE_ALL, token=token)
                result.allowed_tools = None
                return result
        # 用户的部门 -> CMDB 部门（cmdb_dept 是平台 sys_department 的物化路径镜像，
        # 两棵树用 platform_dept_id 关联）
        rows = repo._rows(conn, "SELECT d.dept_id AS dept_id, d.dept_path AS dept_path "
                                 "FROM sys_user_department ud "
                                 "JOIN cmdb_dept d ON d.platform_dept_id = ud.dept_id "
                                 "WHERE ud.user_id = %s", [uid])
        if rows:
            dept_paths = [r["dept_path"] for r in rows]
            dept_ids = [r["dept_id"] for r in rows]
            scope = ai_tools.SCOPE_DEPT_SUB
        role_ids = [r["role_id"] for r in roles]
        granted, has_grant = repo.list_granted_tools(repo.get_ai_conn(app_config),
                                                     account=account,
                                                     dept_ids=dept_ids, role_ids=role_ids)
        allowed = granted if has_grant else set(ai_runtime.DEFAULT_TOOL_CODES)
    except Exception as e:
        print("数据范围解析失败: %s" % e)
    result = ai_tools.Scope.of(account=account, dept_paths=dept_paths, scope=scope, token=token)
    result.allowed_tools = allowed
    return result


def _user_id(app_config, account):
    conn = repo.get_conn(app_config)
    rows = repo._rows(conn, "SELECT user_id FROM sys_user WHERE account = %s", [account])
    return rows[0]["user_id"] if rows else None


def make_app():
    app = tornado.web.Application([
        (r"/healthz", HealthHandler),
        (r"/api/cmdb/ci-types", CiTypeHandler),
        (r"/api/cmdb/dept-tree", DeptTreeHandler),
        (r"/api/cmdb/ci", CiListHandler),
        (r"/api/cmdb/ci/detail", CiDetailHandler),
        (r"/api/cmdb/ci/(\d+)", CiDetailHandler),
        (r"/api/cmdb/ci/(\d+)/relations", CiRelationHandler),
        (r"/api/cmdb/ci/(\d+)/topo", TopoHandler),
        (r"/api/cmdb/topo", AppTopoHandler),
        (r"/api/cmdb/stat/my", StatMyHandler),
        (r"/api/cmdb/stat/dept", StatDeptHandler),
        (r"/api/cmdb/search", SearchHandler),
        # 跨域只读接口：AI 底座靠它拿数据范围与领域知识
        (r"/api/cmdb/scope", ScopeHandler),
        (r"/api/cmdb/domain-knowledge", DomainKnowledgeHandler),
    ], debug=False, autoreload=False)
    app.app_config = cfg.get_config()
    app.settings.setdefault("identity_cache", {})
    return app


def main():
    conf = cfg.get_config()
    app = make_app()
    port = int(os.environ.get("SERVER_PORT", conf.get("server", {}).get("port", 9070)))
    app.listen(port, address=conf.get("server", {}).get("host", "0.0.0.0"))
    print("配置来源：%s" % ("Nacos 配置中心" if cfg.config_source() == "nacos" else "本地文件"))

    # 注册到 Nacos（注册中心）：APISIX 网关后续可用 discovery_type=nacos 做上游发现
    nacos_reg = None
    try:
        from cmdb import nacos_client
        nacos_reg = nacos_client.register_current_service(port)
    except Exception as e:
        print("Nacos 注册跳过（不影响主服务）: %s" % e)

    # 启动 MCP Server：本服务对外暴露 CMDB 工具（AI 底座通过 MCP 消费）
    try:
        from cmdb import mcp_server
        mcp_server.start(conf)
        print("cmdb MCP Server 已启动")
    except Exception as e:
        print("MCP Server 启动失败（不影响主服务）: %s" % e)

    print("cps-cmdb-service listening on %d" % port)
    try:
        tornado.ioloop.IOLoop.current().start()
    finally:
        if nacos_reg is not None:
            try:
                nacos_reg.stop()
            except Exception:
                pass
