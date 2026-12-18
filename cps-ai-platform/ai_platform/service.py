# -*- coding: utf-8 -*-
"""AI 能力平台服务（底座 + 治理，合一个进程）。

一个服务两套接口：
  - /api/ai-base/*  底座运行时（对话/范围/装配/工作区/Agent 会话）
  - /api/ai/*       能力治理（Skill/MCP/插件/授权/能力包/飞书）

工具来自各业务域的 MCP Server（CMDB 域的 :9071），平台本身不实现业务工具。

接口：
    POST /api/ai-base/chat              对话（SSE 流式）
    GET  /api/ai-base/scope             某个账号的数据范围与可用工具（转发 CMDB 域）
    GET  /api/ai-base/tools             某个账号实际会装上的工具（诊断用）
    GET  /api/ai-base/workspace         AgentScope 工作区状态
    ALL  /api/ai-base/agent/*           Agent 实例管理（代理 AgentScope app）
    ALL  /api/ai-base/session/*         会话管理（代理 AgentScope app）
"""
import io
import json
import time
import os
import re
import zipfile
import urllib.error
import urllib.request
from datetime import date, datetime

import tornado.ioloop
import tornado.web

from ai_platform import config as cfg
from ai_platform import permissions
from ai_platform import repository as repo
from ai_platform import runtime
from ai_platform import workspace as ws_mod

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


# 身份（user_id → 账号名）缓存的存活秒数。
IDENTITY_CACHE_TTL = 60.0


class BaseHandler(tornado.web.RequestHandler):
    """所有接口的基类：统一响应格式 + 身份解析（信任客户端传的身份头）。"""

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
        try:
            body = json.loads(self.request.body.decode("utf-8"))
            return body if isinstance(body, dict) else None
        except Exception:
            return None

    def current_token(self):
        return self.request.headers.get("Token") or self.request.headers.get("token")

    async def current_account(self):
        """当前账号。

        **身份来源：客户端传的身份头**（不再验 token）——
        与 CMDB 服务、CMDB MCP Server 一致（网关只做路由，鉴权各服务自己做）。

        优先级：
          1. `X-Account` —— 账号名（前端直接给）
          2. `X-User-Id` —— 数字 user_id（网关注入的旧格式），反查账号名

        ⚠️ 只要能访问到这个端口就能冒充任意账号，
        部署时必须**端口收口**（只绑 127.0.0.1 / 只允许 nginx 访问）。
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
        account = repo.account_by_user_id(self.app_config, user_id)
        if account:
            cache[("uid", user_id)] = (account, now)
            for k in [k for k, v in cache.items() if now - v[1] >= IDENTITY_CACHE_TTL]:
                cache.pop(k, None)
        return account

    async def check_perm(self, account):
        """接口级授权：按 (method, path) 校验当前用户有没有权限。

        规则（与 CMDB 服务一致）：
          - 只有**纳管**的 path（auth_menu_resource 里有规则的）才强制校验，
            没纳管的放行（渐进：配了才拦）
          - 超管放行
          - 判定本身出错时放行（可用性优先），但会把异常打出来
        返回 False 时已经写过错误响应（403）。
        """
        try:
            conn = repo.get_platform_conn(self.app_config)
            uid = repo.user_id_by_account(self.app_config, account)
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

    def is_super_admin(self, account):
        """账号是不是超管（查平台 RBAC 库）。"""
        try:
            conn = repo.get_platform_conn(self.app_config)
            uid = repo.user_id_by_account(self.app_config, account)
            rows = repo._rows(
                conn,
                "SELECT 1 FROM auth_user_role ur JOIN auth_role r ON r.role_id = ur.role_id "
                " WHERE ur.user_id = %s AND r.issuperadmin = true LIMIT 1", [uid])
            return bool(rows)
        except Exception:
            return False

    async def require_account(self):
        """要求：已登录 **且** 有该接口的权限。"""
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return None
        if not await self.check_perm(account):
            return None
        return account

    def refresh_workspace(self):
        """重建 AgentScope 工作区（技能与 MCP 配置）。

        平台合一后这是**进程内**调用 —— 治理 API 和运行时在同一个服务里，
        不用再跨 HTTP 通知一次。
        """
        try:
            from ai_platform import capabilities
            capabilities.materialize(self.app_config)
        except Exception as e:
            print("工作区刷新失败（不影响数据落库）: %s" % e)


# ------------------------------------------------------------------ 对话

class ChatHandler(BaseHandler):
    """对话（SSE 流式）。"""

    async def post(self):
        body = self.get_json_body() or {}
        question = (body.get("question") or "").strip()
        if not question:
            write_error(self, "问题不能为空", code=400)
            return
        account = await self.require_account()
        if not account:
            return
        token = self.current_token()

        # 数据范围与可用能力由 CMDB 域判定（部门归属是那边的语义）
        allowed = runtime.resolve_allowed(self.app_config, account, token=token)
        allowed_tools = allowed.get("tools")
        allowed_skills = allowed.get("skills")

        # 长期记忆：每个用户一个目录（ReMe），不可用时自动降级为不启用
        middlewares = None
        try:
            from ai_platform import memory
            mw = memory.build_memory_middleware(self.app_config, user_id=account)
            if mw is not None:
                middlewares = [mw]
        except Exception as e:
            print("记忆中间件初始化失败（本次不启用记忆）: %s" % e)

        self.set_header("Content-Type", "text/event-stream; charset=utf-8")
        self.set_header("Cache-Control", "no-cache")
        self.set_header("Connection", "keep-alive")
        self.set_header("X-Accel-Buffering", "no")  # nginx 不缓冲，保证逐字输出
        self.set_header("Access-Control-Allow-Origin", "*")

        try:
            async for evt in runtime.chat(self.app_config, question, token=token,
                                          account=account,
                                          allowed_tools=allowed_tools,
                                          allowed_skills=allowed_skills,
                                          skill_codes=body.get("skillCodes") or None,
                                          mcp_codes=body.get("mcpCodes") or None,
                                          middlewares=middlewares):
                self.write("data: %s\n\n" % json.dumps(evt, ensure_ascii=False, default=_json_default))
                await self.flush()
        except Exception as e:
            try:
                if not self._finished:
                    self.write("data: %s\n\n" % json.dumps(
                        {"type": "error", "message": str(e)}, ensure_ascii=False))
                    await self.flush()
            except Exception:
                pass
        try:
            self.finish()
        except Exception:
            pass


class ScopeHandler(BaseHandler):
    """某个账号的数据范围与可用工具（转发 CMDB 域）。"""

    async def get(self):
        # 身份取**调用者自己**（不是 ?account= 参数）：原来允许传别人的账号名
        # 去查他的 scope/tools/能力包，那等于谁都能查超管的数据。
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return
        if not await self.check_perm(account):
            return
        target = self.get_argument("account", "") or account
        if target != account and not self.is_super_admin(account):
            write_error(self, "无权查看其他账号的信息", code=403)
            return
        token = self.current_token()
        try:
            data = repo.fetch_scope(self.app_config, account, token=token)
            write_json(self, data=data)
        except Exception as e:
            write_error(self, "取 scope 失败: %s" % e, code=502)


class ToolsHandler(BaseHandler):
    """某个账号实际会装上哪些工具（诊断用）。"""

    async def get(self):
        # 身份取**调用者自己**（不是 ?account= 参数）：原来允许传别人的账号名
        # 去查他的 scope/tools/能力包，那等于谁都能查超管的数据。
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return
        if not await self.check_perm(account):
            return
        target = self.get_argument("account", "") or account
        if target != account and not self.is_super_admin(account):
            write_error(self, "无权查看其他账号的信息", code=403)
            return
        token = self.current_token()
        allowed = None
        try:
            scope = repo.fetch_scope(self.app_config, account, token=token) or {}
            allowed = scope.get("allowed_tools")
        except Exception as e:
            print("取 scope 失败: %s" % e)
        _tk, info = await runtime.build_toolkit(self.app_config, token=token,
                                                 allowed_tools=allowed)
        write_json(self, data=info)


class WorkspaceHandler(BaseHandler):
    """AgentScope 工作区状态（顺带物化一次）。"""

    async def get(self):
        if not await self.require_account():
            return
        try:
            from ai_platform import capabilities
            data = capabilities.workspace_summary(self.app_config)
            write_json(self, data=data)
        except Exception as e:
            write_error(self, "工作区读取失败: %s" % e, code=500)

    async def post(self):
        """手动触发重建。"""
        if not await self.require_account():
            return
        try:
            from ai_platform import capabilities
            data = capabilities.materialize(self.app_config)
            write_json(self, data={"workspace": data.get("workspace"),
                                   "skills": data.get("skills")})
        except Exception as e:
            write_error(self, "工作区重建失败: %s" % e, code=500)


class CapabilityHandler(BaseHandler):
    """某个账号的**能力套餐**：他被授权了哪些技能 / 工具 / MCP。

    对话统一在平台做，前端先用这个接口渲染「能力选择器」。
    """

    async def get(self):
        # 身份取**调用者自己**（不是 ?account= 参数）：原来允许传别人的账号名
        # 去查他的 scope/tools/能力包，那等于谁都能查超管的数据。
        account = await self.current_account()
        if not account:
            write_error(self, "未登录或登录已过期", code=401)
            return
        if not await self.check_perm(account):
            return
        target = self.get_argument("account", "") or account
        if target != account and not self.is_super_admin(account):
            write_error(self, "无权查看其他账号的信息", code=403)
            return
        from ai_platform import capabilities
        try:
            data = capabilities.bundle_for(self.app_config, account,
                                           token=self.current_token())
            write_json(self, data=data)
        except Exception as e:
            write_error(self, "取能力套餐失败: %s" % e, code=500)


class AgentScopeProxyHandler(BaseHandler):
    """把 AgentScope app（FastAPI, :8001）的 agent/session 类接口代理过来。"""

    async def _proxy(self, method):
        if not await self.require_account():
            return
        base = self.app_config.get("agentscope", {}).get("base-url", "")
        if not base:
            write_error(self, "未配置 agentscope.base-url", code=500)
            return
        path = self.request.path[len("/api/ai-base"):] or "/"
        url = base.rstrip("/") + path
        if self.request.query:
            url += "?" + self.request.query
        body = self.request.body or None
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Content-Type", self.request.headers.get("Content-Type",
                                                                "application/json"))
        token = self.current_token()
        if token:
            req.add_header("Token", token)
        # 框架只认 X-User-ID
        account = await self.current_account()
        if account:
            req.add_header("X-User-ID", account)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
                self.set_status(resp.status)
                self.set_header("Content-Type", resp.headers.get("Content-Type",
                                                                 "application/json"))
                self.write(raw)
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "ignore")
            self.set_status(e.code)
            self.set_header("Content-Type", "application/json; charset=utf-8")
            self.write(raw or json.dumps({"code": e.code, "message": "upstream error"}))
        except Exception as e:
            write_error(self, "AgentScope app 调用失败: %s" % e, code=502)

    async def get(self, *args, **kwargs):
        await self._proxy("GET")

    async def post(self, *args, **kwargs):
        await self._proxy("POST")

    async def patch(self, *args, **kwargs):
        await self._proxy("PATCH")

    async def put(self, *args, **kwargs):
        await self._proxy("PUT")

    async def delete(self, *args, **kwargs):
        await self._proxy("DELETE")


class CapabilityCrudHandler(BaseHandler):
    """Skill / MCP Server / 插件 的统一管理接口。

    三个实体的差别只在表名与主键，所以用一张表映射收敛。
    """

    ENTITIES = {
        "skill": ("cmdb_skill", "skill_id", "skill_code"),
        "mcp": ("cmdb_mcp_server", "mcp_id", "mcp_code"),
        "plugin": ("cmdb_plugin", "plugin_id", "plugin_code"),
    }
    # 各表里存 JSON 的列，读出来要反序列化
    JSON_COLUMNS = ("config", "args", "enabled_tools", "agent_ids")

    def _entity(self, kind):
        ent = self.ENTITIES.get(kind)
        if not ent:
            write_error(self, "未知资源类型: %s" % kind, code=400)
            return None
        return ent

    def _normalize(self, rows):
        for r in rows:
            for col in self.JSON_COLUMNS:
                if col in r:
                    r[col] = repo._parse_json(r.get(col))
            if "content_md" in r:
                r["content_md"] = repo._read_text(r.get("content_md"))
        return rows

    async def get(self, kind):
        if not await self.require_account():
            return
        ent = self._entity(kind)
        if not ent:
            return
        table, _pk, code_col = ent
        conn = repo.get_conn(self.app_config)
        rows = repo._rows(conn, "SELECT * FROM %s ORDER BY %s" % (table, code_col), [])
        write_json(self, data=self._normalize(rows))

    async def post(self, kind):
        if not await self.require_account():
            return
        ent = self._entity(kind)
        if not ent:
            return
        table, pk, code_col = ent
        body = self.get_json_body() or {}
        conn = repo.get_conn(self.app_config)

        exists = None
        if body.get(pk):
            rows = repo._rows(conn, "SELECT %s FROM %s WHERE %s = %%s" % (pk, table, pk),
                              [body[pk]])
            exists = rows[0] if rows else None
        elif code_col and body.get(code_col):
            # 没带主键但业务编码已存在 -> 当成更新。
            # （skill_code / mcp_code / plugin_code 是自然键，
            #   否则同一个编码会被 INSERT 成多行，工作区物化时谁覆盖谁不确定）
            rows = repo._rows(conn, "SELECT %s FROM %s WHERE %s = %%s" % (pk, table, code_col),
                              [body[code_col]])
            exists = rows[0] if rows else None

        if exists:
            sets, values = [], []
            for k, v in body.items():
                if k in (pk, "create_time", "modify_time"):
                    continue
                sets.append("%s = %%s" % k)
                values.append(v)
            sets.append("modify_time = CURRENT_TIMESTAMP")
            repo._execute(conn, "UPDATE %s SET %s WHERE %s = %%s" % (table, ", ".join(sets), pk),
                          values + [exists[pk]])
            write_json(self, data={"updated": True, pk: exists[pk]})
        else:
            cols, vals, values = [], [], []
            for k, v in body.items():
                if k in (pk, "create_time", "modify_time"):
                    continue
                cols.append(k)
                vals.append("%s")
                values.append(v)
            repo._execute(conn, "INSERT INTO %s (%s, create_time, modify_time) "
                                "VALUES (%s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                          % (table, ", ".join(cols), ", ".join(vals)), values)
            write_json(self, data={"created": True})
        self.refresh_workspace()

    async def delete(self, kind):
        if not await self.require_account():
            return
        ent = self._entity(kind)
        if not ent:
            return
        table, pk, _code_col = ent
        body = self.get_json_body() or {}
        if not body.get(pk):
            write_error(self, "缺少主键: %s" % pk, code=400)
            return
        conn = repo.get_conn(self.app_config)
        repo._execute(conn, "DELETE FROM %s WHERE %s = %%s" % (table, pk), [body[pk]])
        self.refresh_workspace()
        write_json(self, data={"deleted": True})

class PackageHandler(BaseHandler):
    """技能 / 插件的**包**（zip）导入导出。

    为什么要有包：AgentScope 的技能在磁盘上是一个目录（``SKILL.md`` + 可选的
    scripts/ references/ assets/），单靠数据库的一个文本字段存不下。
    插件生态里也都是这个惯例（Dify 的 .difypkg、Coze 的插件包）——
    一个 zip 装一个能力，带 manifest。

    zip 的结构：
        <code>/SKILL.md        技能：必须，frontmatter 含 name + description
        <code>/scripts/...      可选：脚本
        <code>/references/...   可选：参考文档
        <code>/assets/...       可选：附件
        manifest.json           插件：{"plugin_code","name","type","entry","config"}
    """

    # 技能包：<code>/SKILL.md（允许多一层目录）
    SKILL_MANIFEST = "SKILL.md"

    def _packages_dir(self):
        ws = (self.app_config.get("ai", {}) or {}).get("workspace") or ""
        if not ws.strip():
            ws = os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "workspace")
        d = os.path.join(ws, "packages")
        os.makedirs(d, exist_ok=True)
        return d

    def _package_path(self, kind, code):
        return os.path.join(self._packages_dir(), "%s-%s.zip" % (kind, code))

    def _kind_from_path(self):
        """从请求路径里判断是 skill 还是 plugin。"""
        path = self.request.path
        if "/plugin/" in path or path.endswith("/plugin/import"):
            return "plugin"
        return "skill"

    # ---- 导入 ----
    async def post(self, *args, **kwargs):
        """上传 zip 包。"""
        if not await self.require_account():
            return
        kind = self._kind_from_path()
        files = self.request.files.get("file") or []
        if not files:
            write_error(self, "缺少上传文件（字段名 file）", code=400)
            return
        raw = files[0]["body"]
        filename = files[0].get("filename") or ""
        try:
            if kind == "skill":
                data = _read_skill_package(raw)
            else:
                data = _read_plugin_package(raw)
        except Exception as e:
            write_error(self, "包解析失败: %s" % e, code=400)
            return

        code = data["code"]
        # 原样保存 zip（导出时原样吐出；物化时解包）
        path = self._package_path(kind, code)
        with open(path, "wb") as fh:
            fh.write(raw)
        # 落库
        conn = repo.get_conn(self.app_config)
        if kind == "skill":
            table, pk = "cmdb_skill", "skill_id"
            row = repo._rows(conn, "SELECT skill_id FROM cmdb_skill WHERE skill_code = %s", [code])
            payload = {"skill_code": code, "name": data["name"],
                       "description": data["description"], "content_md": data["content_md"],
                       "version": data.get("version") or "1.0.0", "status": "enabled"}
        else:
            table, pk = "cmdb_plugin", "plugin_id"
            row = repo._rows(conn, "SELECT plugin_id FROM cmdb_plugin WHERE plugin_code = %s", [code])
            payload = {"plugin_code": code, "name": data["name"], "type": data.get("type") or "agent",
                       "entry": data.get("entry"), "config": json.dumps(data.get("config") or {},
                                                                        ensure_ascii=False),
                       "status": "enabled"}
        if row:
            sets, values = [], []
            for k, v in payload.items():
                sets.append("%s = %%s" % k)
                values.append(v)
            sets.append("modify_time = CURRENT_TIMESTAMP")
            repo._execute(conn, "UPDATE %s SET %s WHERE %s = %%s" % (table, ", ".join(sets), pk),
                          values + [row[0][pk]])
        else:
            cols = list(payload.keys())
            repo._execute(conn, "INSERT INTO %s (%s, create_time, modify_time) VALUES (%s, "
                                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                          % (table, ", ".join(cols), ", ".join(["%s"] * len(cols))),
                          [payload[c] for c in cols])
        self.refresh_workspace()
        write_json(self, data={"code": code, "name": data["name"], "files": data.get("files", [])})

    # ---- 导出 ----
    async def get(self, *args, **kwargs):
        if not await self.require_account():
            return
        kind = args[0] if args else self._kind_from_path()
        code = args[1] if len(args) > 1 else ""
        path = self._package_path(kind, code)
        if not os.path.exists(path):
            write_error(self, "该能力没有导入过包，无法导出", code=404)
            return
        with open(path, "rb") as fh:
            body = fh.read()
        self.set_header("Content-Type", "application/zip")
        self.set_header("Content-Disposition",
                        'attachment; filename="%s-%s.zip"' % (kind, code))
        self.write(body)

class GrantHandler(BaseHandler):
    """授权下放：部门 / 角色 / 人员 -> AI 能力。"""

    async def get(self):
        if not await self.require_account():
            return
        conn = repo.get_conn(self.app_config)
        rows = repo._rows(conn, "SELECT * FROM cmdb_ai_grant ORDER BY grant_id", [])
        for r in rows:
            r["agent_ids"] = repo._parse_json(r.get("agent_ids"))
        write_json(self, data=rows)

    async def post(self):
        if not await self.require_account():
            return
        body = self.get_json_body() or {}
        conn = repo.get_conn(self.app_config)
        for field in ("subject_type", "subject_id", "target_type", "target_code"):
            if not body.get(field):
                write_error(self, "缺少字段: %s" % field, code=400)
                return
        exists = repo._rows(conn, "SELECT grant_id FROM cmdb_ai_grant WHERE subject_type = %s "
                                   "AND subject_id = %s AND target_type = %s AND target_code = %s",
                            [body["subject_type"], body["subject_id"],
                             body["target_type"], body["target_code"]])
        if exists:
            write_json(self, data={"grant_id": exists[0]["grant_id"], "updated": True})
            return
        repo._execute(conn, "INSERT INTO cmdb_ai_grant (subject_type, subject_id, target_type, "
                            "target_code, scope, granted_by, granted_at) "
                            "VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)",
                      [body["subject_type"], str(body["subject_id"]),
                       body["target_type"], body["target_code"],
                       body.get("scope", "dept"),
                       body.get("granted_by")])
        write_json(self, data={"created": True})

    async def delete(self):
        if not await self.require_account():
            return
        body = self.get_json_body() or {}
        if not body.get("grant_id"):
            write_error(self, "缺少 grant_id", code=400)
            return
        conn = repo.get_conn(self.app_config)
        repo._execute(conn, "DELETE FROM cmdb_ai_grant WHERE grant_id = %s", [body["grant_id"]])
        write_json(self, data={"deleted": True})

class FeishuSyncHandler(BaseHandler):
    """把飞书通道同步到 AgentScope 的 channel（框架负责长连接）。"""

    async def post(self):
        if not await self.require_account():
            return
        body = self.get_json_body() or {}
        channel_id = body.get("channel_id")
        if not channel_id:
            write_error(self, "缺少 channel_id", code=400)
            return
        from ai_platform import feishu
        # 密钥只存引用（app_secret_ref），这里按需取；取不到就不同步
        lookup = _secret_lookup(self.app_config, body.get("channel_id"))
        result = feishu.sync_channel(self.app_config, int(channel_id),
                                      agent_id=body.get("agent_id"),
                                      credential_lookup=lookup)
        write_json(self, data=result)

    async def get(self):
        """框架侧已注册的通道。"""
        if not await self.require_account():
            return
        from ai_platform import feishu
        write_json(self, data=feishu.list_framework_channels(self.app_config))


def _secret_lookup(app_config, channel_id):
    """按引用取飞书密钥。

    生产里接密钥管理（KMS / 配置中心）；本地开发直接从环境变量取：
        FEISHU_APP_ID / FEISHU_APP_SECRET
    """
    import os

    def _lookup(row):
        app_id = os.environ.get("FEISHU_APP_ID") or ""
        secret = os.environ.get("FEISHU_APP_SECRET") or ""
        if not (app_id and secret):
            return {}
        return {"app_id": app_id, "app_secret": secret}
    return _lookup


class FeishuHandler(BaseHandler):
    """飞书 IM 长连接通道 / 授权 / 身份映射。"""

    TABLES = {
        "channel": ("cmdb_feishu_channel", "channel_id", "channel_code"),
        "grant": ("cmdb_feishu_grant", "grant_id", None),
        "identity": ("cmdb_feishu_identity", "id", None),
    }

    def _entity(self, kind):
        ent = self.TABLES.get(kind)
        if not ent:
            write_error(self, "未知资源类型: %s" % kind, code=400)
            return None
        return ent

    async def get(self, kind):
        if not await self.require_account():
            return
        ent = self._entity(kind)
        if not ent:
            return
        table, _pk, _code = ent
        conn = repo.get_conn(self.app_config)
        rows = repo._rows(conn, "SELECT * FROM %s ORDER BY %s" % (table, _pk), [])
        for r in rows:
            if "agent_ids" in r:
                r["agent_ids"] = repo._parse_json(r.get("agent_ids"))
        write_json(self, data=rows)

    async def post(self, kind):
        if not await self.require_account():
            return
        ent = self._entity(kind)
        if not ent:
            return
        table, pk, _code = ent
        body = self.get_json_body() or {}
        conn = repo.get_conn(self.app_config)
        exists = None
        if body.get(pk):
            rows = repo._rows(conn, "SELECT %s FROM %s WHERE %s = %%s" % (pk, table, pk),
                              [body[pk]])
            exists = rows[0] if rows else None
        if exists:
            sets, values = [], []
            for k, v in body.items():
                if k in (pk, "create_time", "modify_time", "granted_at", "bound_at"):
                    continue
                sets.append("%s = %%s" % k)
                values.append(v)
            if table != "cmdb_feishu_grant":
                sets.append("modify_time = CURRENT_TIMESTAMP")
            repo._execute(conn, "UPDATE %s SET %s WHERE %s = %%s" % (table, ", ".join(sets), pk),
                          values + [exists[pk]])
            write_json(self, data={"updated": True, pk: exists[pk]})
        else:
            cols, vals, values = [], [], []
            now_cols = []
            for k, v in body.items():
                if k in (pk, "create_time", "modify_time"):
                    continue
                cols.append(k)
                vals.append("%s")
                values.append(v)
            if table == "cmdb_feishu_grant":
                now_cols = ["granted_at"]
            elif table == "cmdb_feishu_identity":
                now_cols = ["bound_at"]
            else:
                now_cols = ["create_time", "modify_time"]
            all_cols = cols + now_cols
            all_vals = vals + ["CURRENT_TIMESTAMP"] * len(now_cols)
            repo._execute(conn, "INSERT INTO %s (%s) VALUES (%s)"
                          % (table, ", ".join(all_cols), ", ".join(all_vals)), values)
            write_json(self, data={"created": True})

    async def delete(self, kind):
        if not await self.require_account():
            return
        ent = self._entity(kind)
        if not ent:
            return
        table, pk, _code = ent
        body = self.get_json_body() or {}
        if not body.get(pk):
            write_error(self, "缺少主键: %s" % pk, code=400)
            return
        conn = repo.get_conn(self.app_config)
        repo._execute(conn, "DELETE FROM %s WHERE %s = %%s" % (table, pk), [body[pk]])
        write_json(self, data={"deleted": True})


class HealthHandler(tornado.web.RequestHandler):
    def get(self):
        write_json(self, data={"status": "ok", "service": "cps-ai-base-service"})


# ------------------------------------------------------------------ 包解析

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)


def _parse_frontmatter(text):
    """解析 SKILL.md 的 yaml 风格 frontmatter，返回 dict。"""
    m = _FRONTMATTER_RE.match(text or "")
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip().strip('"').strip("'")
        out[k.strip()] = v
    return out


def _read_skill_package(raw):
    """解析技能包：必须有 SKILL.md，frontmatter 里要有 name 与 description。"""
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        skill_files = [n for n in names if n.lower().endswith("skill.md")]
        if not skill_files:
            raise ValueError("包里没有 SKILL.md")
        # 取最短路径的那个（顶层优先）
        skill_files.sort(key=len)
        skill_path = skill_files[0]
        root = skill_path.rsplit("/", 1)[0] if "/" in skill_path else ""
        text = zf.read(skill_path).decode("utf-8", "ignore")
        fm = _parse_frontmatter(text)
        code = (root.split("/")[-1] if root else "") or fm.get("name") or ""
        code = re.sub(r"[^a-zA-Z0-9_-]", "-", code).strip("-")
        if not code:
            raise ValueError("无法确定技能编码（目录名 / frontmatter.name 都没有）")
        if not fm.get("name") or not fm.get("description"):
            raise ValueError("SKILL.md 的 frontmatter 必须同时有 name 与 description")
        files = [n for n in names if n != skill_path]
        return {
            "code": code,
            "name": fm.get("name"),
            "description": fm.get("description"),
            "version": fm.get("version") or "1.0.0",
            "content_md": text,
            "files": files,
        }


def _read_plugin_package(raw):
    """解析插件包：需要 manifest.json（也可以只有它）。"""
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        manifest = None
        for n in names:
            if n.lower().endswith("manifest.json"):
                manifest = json.loads(zf.read(n).decode("utf-8", "ignore"))
                break
        if manifest is None:
            raise ValueError("包里没有 manifest.json")
        code = manifest.get("plugin_code") or manifest.get("code")
        if not code:
            raise ValueError("manifest.json 缺 plugin_code")
        code = re.sub(r"[^a-zA-Z0-9_-]", "-", str(code)).strip("-")
        return {
            "code": code,
            "name": manifest.get("name") or code,
            "type": manifest.get("type") or "agent",
            "entry": manifest.get("entry"),
            "config": manifest.get("config") or {},
            "files": [n for n in names if not n.lower().endswith("manifest.json")],
        }


# ------------------------------------------------------------------ 入口

def make_app():
    app = tornado.web.Application([
        (r"/healthz", HealthHandler),
        # ---- 底座运行时 ----
        (r"/api/ai-base/chat", ChatHandler),
        (r"/api/ai-base/scope", ScopeHandler),
        (r"/api/ai-base/tools", ToolsHandler),
        (r"/api/ai-base/workspace", WorkspaceHandler),
        (r"/api/ai-base/capabilities", CapabilityHandler),
        (r"/api/ai-base/agent(/.*)?", AgentScopeProxyHandler),
        (r"/api/ai-base/session(/.*)?", AgentScopeProxyHandler),
        # ---- 能力治理 ----
        (r"/api/ai/(skill|plugin)/import", PackageHandler),
        (r"/api/ai/(skill|plugin)/([a-zA-Z0-9_-]+)/export", PackageHandler),
        (r"/api/ai/(skill|mcp|plugin)", CapabilityCrudHandler),
        (r"/api/ai/grant", GrantHandler),
        (r"/api/ai/feishu/(channel|grant|identity)", FeishuHandler),
        (r"/api/ai/feishu/sync", FeishuSyncHandler),
    ], debug=False, autoreload=False)
    app.app_config = cfg.get_config()
    app.settings.setdefault("identity_cache", {})
    return app


def main():
    conf = cfg.get_config()
    app = make_app()
    port = int(os.environ.get("SERVER_PORT", conf.get("server", {}).get("port", 9073)))
    app.listen(port, address=conf.get("server", {}).get("host", "0.0.0.0"))
    print("配置来源：%s" % ("Nacos 配置中心" if cfg.config_source() == "nacos" else "本地文件"))

    # 注册到 Nacos（注册中心）：APISIX 网关后续可用 discovery_type=nacos 做上游发现
    nacos_reg = None
    try:
        from ai_platform import nacos_client
        nacos_reg = nacos_client.register_current_service(port)
    except Exception as e:
        print("Nacos 注册跳过（不影响主服务）: %s" % e)

    # 启动时物化一次工作区（技能 / MCP 配置 / 领域知识）
    try:
        conn = repo.get_conn(conf)
        try:
            knowledge = repo.fetch_domain_knowledge(conf)
        except Exception as e:
            # 领域知识来自 CMDB 域，它没起也不该阻塞物化（只是 KNOWLEDGE.md 暂时为空）
            print("取领域知识失败（先物化技能与 MCP 配置）: %s" % e)
            knowledge = {}
        info = ws_mod.materialize(conf, conn, domain_knowledge=knowledge)
        print("工作区已物化: %s（技能 %s）" % (info["workspace"], ",".join(info["skills"])))
    except Exception as e:
        print("工作区物化失败（不影响主服务）: %s" % e)

    # AgentScope app 跑在同进程的后台线程里（独立事件循环）
    try:
        from ai_platform import agent_app
        agent_app.start_agent_app(conf)
    except Exception as e:
        print("AgentScope app 启动失败（不影响主服务）: %s" % e)

    # 把配置里的模型注册成凭据，并让 CMDB 助手的会话都绑上它
    # （框架的模型挂在会话上，不绑的话 WebUI 会拿 claude-* 去打 MiniMax，发消息必失败）
    try:
        import time as _time
        from ai_platform import model_setup
        for _ in range(30):
            try:
                if model_setup.ensure_agent_model(conf):
                    break
            except Exception as e:
                print("模型注册失败（不影响主服务）: %s" % e)
                break
            _time.sleep(1)
    except Exception as e:
        print("模型注册跳过: %s" % e)

    print("cps-ai-platform listening on %s" % port)
    try:
        tornado.ioloop.IOLoop.current().start()
    finally:
        if nacos_reg is not None:
            try:
                nacos_reg.stop()
            except Exception:
                pass


if __name__ == "__main__":
    main()
