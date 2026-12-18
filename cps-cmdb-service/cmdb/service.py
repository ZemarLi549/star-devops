# -*- coding: utf-8 -*-
"""CMDB 智能查询服务（应用系统 / 数据库 / 中间件 / 虚拟机 / 物理机）。

沿用 cps-ai-productivity-service 的工程惯例：Tornado + YAML 配置 + /healthz。
"""
import json
import os
import re
import time
from datetime import date, datetime

import tornado.ioloop
import tornado.web
from tornado.httpclient import AsyncHTTPClient, HTTPRequest

from cmdb import config as cfg
from cmdb import permissions
from cmdb import repository as repo

# 身份（token → 账号）缓存的存活秒数。见 current_account 的注释。
IDENTITY_CACHE_TTL = 60.0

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

        **身份来源：客户端传的身份头**（不再验 token）。

        部署方案：网关只做路由与静态资源，鉴权由各服务自己做，
        而「当前是谁」由前端带上身份头 —— 这与 MCP Server 的既有做法一致
        （cmdb/mcp_server.py 的 _resolve_account：框架侧的 Agent 运行时
        没有 JWT，本来就靠 X-User-ID 传账号）。

        优先级：
          1. `X-Account` —— 账号名（前端直接给）
          2. `X-User-Id` —— 数字 user_id（网关注入的旧格式），反查账号名

        **不验 token**：auth-all 只负责登录、菜单、角色授权，
        每个请求的鉴权在服务本地做（判身份 + 判接口权限）。

        ⚠️ 这个选择的代价：**只要能访问到这个端口，就能冒充任意账号**
        （`curl -H "X-Account: admin"` 即是管理员）。
        唯一的防线是**端口收口**（只绑 127.0.0.1 / 只允许 nginx 访问），
        部署时务必确认。
        """
        account = self.request.headers.get("X-Account") or self.request.headers.get("x-account")
        if account:
            return account
        uid = self.request.headers.get("X-User-Id") or self.request.headers.get("x-user-id")
        if uid and str(uid).isdigit():
            return self.account_by_user_id(int(uid))
        # 不再有 token 兜底：身份**只**来自请求头。
        # 调用方（前端 / 内部服务）必须带 X-Account 或 X-User-Id。
        return None

    def account_by_user_id(self, user_id):
        """数字 user_id → 账号名（带 TTL 缓存；这个反查要查库）。"""
        cache = self.settings.setdefault("identity_cache", {})
        now = time.time()
        hit = cache.get(("uid", user_id))
        if hit and now - hit[1] < IDENTITY_CACHE_TTL:
            return hit[0]
        try:
            conn = repo.get_conn(self.app_config)
            rows = repo._rows(conn, "SELECT account FROM auth_user WHERE user_id = %s", [user_id])
        except Exception:
            return None
        if not rows:
            return None
        account = rows[0]["account"]
        cache[("uid", user_id)] = (account, now)
        for k in [k for k, v in cache.items() if now - v[1] >= IDENTITY_CACHE_TTL]:
            cache.pop(k, None)
        return account

    async def check_perm(self, account):
        """接口级授权：按 (method, path) 校验当前用户有没有权限。

        授权模型在 auth-all 的 PG 库里（auth_role_menu → auth_menu_resource），
        这里只是执行点 —— 见 cmdb/permissions.py 的说明。

        规则：
          - 只有**纳管**的 path 才强制校验，没纳管的放行（见 permissions.check_permission）
          - 超管放行
          - 判定本身出错时放行（可用性优先），但会把异常打出来
        返回 False 时已经写过错误响应（403）。
        """
        try:
            conn = repo.get_conn(self.app_config)
            uid = _user_id(self.app_config, account)
            workspace_id = (self.request.headers.get("Workspace-Id")
                            or self.request.headers.get("workspace-id"))
            method = (self.request.method or "GET").upper()
            allowed, reason = permissions.check_permission(
                conn, method, self.request.path, uid, workspace_id
            )
        except Exception as e:
            print("接口授权判定异常（本次放行）: %s" % e)
            return True
        if not allowed:
            print("拒绝访问 %s %s（账号 %s）: %s"
                  % (method, self.request.path, account, reason))
            write_error(self, "没有该接口的权限（%s）" % reason, code=403)
            return False
        return True

    async def require_account(self):
        """要求：已登录 **且** 有该接口的权限。"""
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return None
        if not await self.check_perm(account):
            return None
        return account

    async def require_scope(self):
        """要求登录 + 有权限，并算出这个账号的数据范围。

        子应用的接口**必须**过这一关：
        token 无效/过期 -> 401（前端据此跳登录）；
        权限不足       -> 403；
        有效 -> 返回 scope，查询按范围收敛（部门/本人主备岗）。
        """
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return None
        if not await self.check_perm(account):
            return None
        return build_scope(self.app_config, account)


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


def build_scope(app_config, account):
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
        roles = repo._rows(conn, "SELECT r.role_id, r.role_name, r.issuperadmin FROM auth_user_role ur "
                                 "JOIN auth_role r ON r.role_id = ur.role_id "
                                 "WHERE ur.user_id = %s", [uid])
        for r in roles:
            if int(r.get("issuperadmin") or 0) == 1:
                result = ai_tools.Scope.of(account=account, scope=ai_tools.SCOPE_ALL)
                result.allowed_tools = None
                return result
        # 用户的部门 -> CMDB 部门（cmdb_dept 是平台 auth_department 的物化路径镜像，
        # 两棵树用 platform_dept_id 关联）
        rows = repo._rows(conn, "SELECT d.dept_id AS dept_id, d.dept_path AS dept_path "
                                 "FROM auth_user_department ud "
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
    result = ai_tools.Scope.of(account=account, dept_paths=dept_paths, scope=scope)
    result.allowed_tools = allowed
    return result


def _user_id(app_config, account):
    conn = repo.get_conn(app_config)
    rows = repo._rows(conn, "SELECT user_id FROM auth_user WHERE account = %s", [account])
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
