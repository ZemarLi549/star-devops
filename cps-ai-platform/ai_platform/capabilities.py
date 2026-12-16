# -*- coding: utf-8 -*-
"""能力目录与「能力套餐」。

两个概念：

- **能力目录**（catalog）：平台管着的所有能力 —— Skill / MCP Server / 插件。
  数据在 `cmdb_ai`，物化到 AgentScope 工作区（skills/ + tools.json）。
- **能力套餐**（bundle）：**某个用户**能用的能力集合。
  授权下放（`cmdb_ai_grant`，按部门/角色/人员）决定谁能用哪些 ——
  判定在 **CMDB 域**做（部门归属是平台 RBAC 的语义），平台只消费结果。
"""
import os

from ai_platform import repository as repo
from ai_platform import workspace as ws_mod


# ------------------------------------------------------------------ 物化

def materialize(app_config):
    """按能力目录重建 AgentScope 工作区。"""
    conn = repo.get_conn(app_config)
    knowledge = {}
    try:
        knowledge = repo.fetch_domain_knowledge(app_config)
    except Exception as e:
        # 领域知识来自 CMDB 域，它没起也不该阻塞物化
        print("取领域知识失败（先物化技能与 MCP 配置）: %s" % e)
        knowledge = {}
    return ws_mod.materialize(app_config, conn, domain_knowledge=knowledge)


# ------------------------------------------------------------------ 目录

def list_catalog(app_config):
    """平台的能力目录（所有启用的技能 / MCP / 插件）。"""
    conn = repo.get_conn(app_config)
    skills = repo._rows(conn, "SELECT skill_code, name, description, version, status "
                              "FROM cmdb_skill ORDER BY skill_code", [])
    mcps = repo._rows(conn, "SELECT mcp_code, name, transport, url, status "
                            "FROM cmdb_mcp_server ORDER BY mcp_code", [])
    plugins = repo._rows(conn, "SELECT plugin_code, name, type, entry, status "
                               "FROM cmdb_plugin ORDER BY plugin_code", [])
    return {"skills": skills, "mcps": mcps, "plugins": plugins}


def bundle_for(app_config, account, token=None):
    """某个账号的**能力套餐**：他被授权了哪些技能 / 工具 / MCP。

    授权判定走 CMDB 域的 scope 接口（allowed_tools = 被授权的 target_code 集合；
    技能与插件用同一套 target_code 命名，所以同一份授权同时管住三类能力）。
    """
    scope = {}
    try:
        scope = repo.fetch_scope(app_config, account, token=token) or {}
    except Exception as e:
        print("取 scope 失败: %s" % e)
        scope = {}
    allowed = scope.get("allowed_tools")     # None = 不限制（超管）

    catalog = list_catalog(app_config)
    granted = []
    for group, key in (("skills", "skill_code"), ("mcps", "mcp_code"), ("plugins", "plugin_code")):
        for item in catalog[group]:
            if allowed is None or item.get(key) in allowed:
                granted.append({"kind": group[:-1], "code": item.get(key), "name": item.get("name")})
    return {
        "account": account,
        "scope": scope.get("scope"),
        "deptPaths": scope.get("dept_paths") or [],
        "unrestricted": allowed is None,
        "granted": granted,
        "grantedSkills": [g["code"] for g in granted if g["kind"] == "skill"],
        "grantedTools": [g["code"] for g in granted if g["kind"] != "skill"],
    }


def workspace_summary(app_config):
    """工作区现状（技能目录 + MCP 配置 + 领域知识）。"""
    ws = ws_mod.workspace_dir(app_config)
    skills_dir = os.path.join(ws, "skills")
    skills = sorted(d for d in os.listdir(skills_dir)) if os.path.isdir(skills_dir) else []
    servers = {}
    tools_path = os.path.join(ws, "tools.json")
    if os.path.exists(tools_path):
        try:
            import json
            with open(tools_path, "r", encoding="utf-8") as fh:
                servers = (json.load(fh) or {}).get("mcpServers") or {}
        except Exception:
            servers = {}
    return {
        "workspace": ws,
        "skills": skills,
        "mcpServers": sorted(servers.keys()),
        "tools": tools_path,
        "knowledge": os.path.join(ws, "knowledge", "KNOWLEDGE.md"),
    }
