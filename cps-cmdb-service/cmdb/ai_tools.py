# -*- coding: utf-8 -*-
"""CMDB 查询工具集。

这些函数同时供两处使用：
  1. AgentScope Toolkit 注册为 agent 的工具
  2. MCP Server 暴露给外部 MCP 客户端

每个工具都强制注入**数据范围过滤**（scope），调用方不能自行放宽，
保证「网页大盘看不到的，AI 也问不出来」。
"""
from cmdb import repository as repo

SCOPE_ALL = "all"
SCOPE_DEPT = "dept"
SCOPE_DEPT_SUB = "dept_sub"
SCOPE_SELF = "self"


class Scope:
    """一次调用的数据范围上下文。"""

    def __init__(self, account=None, dept_paths=None, scope=SCOPE_SELF, token=None):
        self.account = account
        self.dept_paths = dept_paths or []
        self.scope = scope
        # 原始 token：透传给 MCP Server，让它按同一个身份解析数据范围
        self.token = token
        # 授权下放算出的可用工具集合（None = 不限制）
        self.allowed_tools = None

    @classmethod
    def of(cls, account=None, dept_paths=None, scope=SCOPE_SELF, token=None):
        return cls(account=account, dept_paths=dept_paths or [],
                   scope=scope or SCOPE_SELF, token=token)

    def to_dict(self):
        return {"account": self.account, "scope": self.scope, "dept_paths": self.dept_paths}


def _scope_clause(scope, alias="c"):
    """返回 (SQL 片段, 参数列表)，实现数据范围过滤。"""
    if scope.scope == SCOPE_ALL:
        return "1 = 1", []
    if scope.scope in (SCOPE_DEPT, SCOPE_DEPT_SUB) and scope.dept_paths:
        clauses, params = [], []
        for i, path in enumerate(scope.dept_paths):
            if scope.scope == SCOPE_DEPT:
                clauses.append("%s.dept_path = :p%d" % (alias, i))
                params.append(path)
            else:
                clauses.append("(%s.dept_path = :p%d OR %s.dept_path LIKE :p%d)" % (alias, i, alias, i))
                params.extend([path, path + "/%"])
        return "(" + " OR ".join(clauses) + ")", params
    # self：只看自己主责/备岗的资源
    if scope.account:
        return ("(%s.maintainer_a = :self_acct OR %s.maintainer_b = :self_acct)" % (alias, alias),
                [scope.account])
    return "1 = 0", []


# ------------------------------------------------------------------ 工具


def cmdb_search(keyword: str, scope: Scope = None, limit: int = 20) -> dict:
    """按名称 / 编码 / IP 检索资源。

    Args:
        keyword: 检索关键字
    """
    scope = scope or Scope()
    conn = repo.get_lake_conn(repo.current_config())
    rows = repo._rows(conn, repo.CI_SELECT + """
 WHERE (c.ci_name LIKE %s OR c.ci_code LIKE %s OR c.ip LIKE %s)
 ORDER BY c.type_code, c.ci_id
""", ["%%%s%%" % keyword] * 3)
    rows = repo.filter_by_scope(rows, scope)
    out = []
    for r in rows[:limit]:
        out.append({
            "ci_id": r["ci_id"], "ci_name": r["ci_name"], "ci_code": r["ci_code"],
            "type_name": r["type_name"], "status": r["status"],
            "maintainer_a": r["maintainer_a"], "maintainer_b": r["maintainer_b"],
            "dept_path": r["dept_path"], "ip": r["ip"],
        })
    return {"keyword": keyword, "count": len(out), "resources": out}


def cmdb_get_maintainer(name: str = None, ci_id: int = None, scope: Scope = None) -> dict:
    """查询某个资源的主岗 / 备岗维护人。

    Args:
        name: 资源名称（模糊）
        ci_id: 资源 id
    """
    scope = scope or Scope()
    conn = repo.get_lake_conn(repo.current_config())
    if ci_id is None:
        found = repo._rows(conn, repo.CI_SELECT + " WHERE c.ci_name LIKE %s", ["%%%s%%" % (name or "")])
        found = repo.filter_by_scope(found, scope)
        if not found:
            return {"found": False, "message": "没有找到匹配且在可见范围内的资源"}
        ci_id = found[0]["ci_id"]
    rows = repo._rows(conn, repo.CI_SELECT + " WHERE c.ci_id = %s", [ci_id])
    rows = repo.filter_by_scope(rows, scope)
    if not rows:
        return {"found": False, "message": "没有找到匹配且在可见范围内的资源"}
    r = rows[0]
    return {
        "found": True,
        "ci_id": r["ci_id"], "ci_name": r["ci_name"], "type_name": r["type_name"],
        "maintainer_a": r["maintainer_a"], "maintainer_b": r["maintainer_b"],
        "dept_path": r["dept_path"], "status": r["status"], "ip": r["ip"],
    }


def cmdb_topology(ci_id: int, scope: Scope = None) -> dict:
    """查询某个资源的上下游拓扑。

    Args:
        ci_id: 起始资源 id
    """
    scope = scope or Scope()
    conn = repo.get_lake_conn(repo.current_config())
    topo = repo.build_topo(conn, int(ci_id))
    nodes = topo.get("nodes") or []
    # 拓扑结果同样要按范围裁剪
    allowed = repo.allowed_ci_ids(conn, scope)
    nodes = [n for n in nodes if n["ci_id"] in allowed]
    keep = {n["ci_id"] for n in nodes}
    edges = [e for e in (topo.get("edges") or []) if e["from"] in keep and e["to"] in keep]
    return {
        "root_ci_id": int(ci_id),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": [{"ci_id": n["ci_id"], "ci_name": n["ci_name"], "type_name": n["type_name"],
                   "status": n["status"], "maintainer_a": n["maintainer_a"],
                   "maintainer_b": n["maintainer_b"]} for n in nodes],
        "edges": [{"from": e["from"], "to": e["to"], "rel_name": e["rel_name"]} for e in edges],
    }


def cmdb_app_topology(app_name: str = None, ci_id: int = None,
                      scope: Scope = None) -> dict:
    """整个应用的拓扑（应用 → 数据库/中间件/负载均衡 → 虚拟机 → 物理机）。

    不按单个服务展开 —— 直接把应用牵出的所有资源与关系一次拉齐。

    Args:
        app_name: 应用名称（模糊），与 ci_id 二选一
        ci_id: 应用资源 id
    """
    scope = scope or Scope()
    conn = repo.get_lake_conn(repo.current_config())
    if ci_id is None:
        if not app_name:
            return {"error": "请给出应用名称或应用 id"}
        rows = repo._rows(conn, repo.CI_SELECT + """
 WHERE c.type_code = 'APP' AND (c.ci_name LIKE %s OR c.ci_code LIKE %s)
 ORDER BY c.ci_id
""", ["%%%s%%" % app_name, "%%%s%%" % app_name])
        if not rows:
            return {"found": False, "message": "没有找到应用: %s" % app_name}
        ci_id = int(rows[0]["ci_id"])
    topo = repo.build_app_topo(conn, int(ci_id))
    nodes = topo.get("nodes") or []
    allowed = repo.allowed_ci_ids(conn, scope)
    nodes = [n for n in nodes if n["ci_id"] in allowed]
    keep = {n["ci_id"] for n in nodes}
    edges = [e for e in (topo.get("edges") or []) if e["from"] in keep and e["to"] in keep]
    root = next((n for n in nodes if n["ci_id"] == int(ci_id)), None)
    return {
        "found": True,
        "app_ci_id": int(ci_id),
        "app_name": (root or {}).get("ci_name"),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "layers": _topo_layers(nodes),
        "nodes": [{"ci_id": n["ci_id"], "ci_name": n["ci_name"], "type_name": n["type_name"],
                   "status": n["status"], "maintainer_a": n["maintainer_a"],
                   "maintainer_b": n["maintainer_b"], "ip": n["ip"],
                   "layer": n.get("depth", 0)} for n in nodes],
        "edges": [{"from": e["from"], "to": e["to"], "rel_name": e["rel_name"]} for e in edges],
    }


def _topo_layers(nodes):
    """按层级（应用 → 中间层 → 虚拟机 → 物理机）分组，方便模型直接分层叙述。"""
    labels = {0: "应用", 1: "数据库/中间件/负载均衡", 2: "虚拟机", 3: "物理机"}
    groups = {}
    for n in nodes:
        d = int(n.get("depth", 0) or 0)
        groups.setdefault(d, []).append(n["ci_name"])
    return [{"layer": d, "label": labels.get(d, "第 %d 层" % d), "resources": groups[d]}
            for d in sorted(groups)]


def cmdb_stat_my(scope: Scope = None) -> dict:
    """统计「我」主责 / 备岗的资源（按类型）。"""
    scope = scope or Scope()
    if not scope.account:
        return {"error": "无法确定当前用户"}
    conn = repo.get_lake_conn(repo.current_config())
    return repo.stat_my(conn, scope.account)


def cmdb_stat_dept(dept_name: str = None, scope: Scope = None) -> dict:
    """统计部门资源分布。

    Args:
        dept_name: 部门名称，留空表示当前可见范围内的全部
    """
    scope = scope or Scope()
    conn = repo.get_lake_conn(repo.current_config())
    dept_id = None
    if dept_name:
        rows = repo._rows(conn, "SELECT dept_id, dept_name, dept_path FROM ci_dept WHERE dept_name = %s", [dept_name])
        if not rows:
            return {"error": "没有找到部门: %s" % dept_name}
        dept_id = rows[0]["dept_id"]
    stat = repo.stat_dept(conn, dept_id)
    if scope.scope != SCOPE_ALL:
        stat = repo.filter_stat_by_scope(conn, stat, scope)
    return stat


def cmdb_list_resources(type_code: str = None, scope: Scope = None, limit: int = 50) -> dict:
    """列出资源（可按类型过滤）。

    Args:
        type_code: 资源类型编码，如 APP / DB / VM
    """
    scope = scope or Scope()
    conn = repo.get_lake_conn(repo.current_config())
    where, params = repo._scope_clause_params(scope)
    sql = repo.CI_SELECT + " WHERE " + where
    if type_code:
        sql += " AND c.type_code = %s"
        params = params + [type_code]
    sql += " ORDER BY c.type_code, c.ci_id"
    rows = repo._rows(conn, sql, params)
    out = [{
        "ci_id": r["ci_id"], "ci_name": r["ci_name"], "ci_code": r["ci_code"],
        "type_name": r["type_name"], "maintainer_a": r["maintainer_a"],
        "maintainer_b": r["maintainer_b"], "dept_path": r["dept_path"],
        "status": r["status"],
    } for r in rows[:limit]]
    return {"count": len(out), "resources": out}


# ------------------------------------------------------------------ 注册表

# AgentScope Toolkit / MCP Server 都按这张表注册，避免两处不一致
TOOL_REGISTRY = [
    ("cmdb_search", cmdb_search, "按名称 / 编码 / IP 检索 CMDB 资源，返回资源清单与主备岗"),
    ("cmdb_get_maintainer", cmdb_get_maintainer, "查询指定资源的主岗(maintainer_a)与备岗(maintainer_b)维护人"),
    ("cmdb_topology", cmdb_topology, "查询资源的上下游拓扑（应用→数据库/中间件→虚拟机→物理机）"),
    ("cmdb_app_topology", cmdb_app_topology, "查询整个应用的拓扑（应用→数据库/中间件/负载均衡→虚拟机→物理机）"),
    ("cmdb_stat_my", cmdb_stat_my, "统计当前用户主责与备岗的资源数量（按资源类型）"),
    ("cmdb_stat_dept", cmdb_stat_dept, "统计部门（含子部门）的资源分布"),
    ("cmdb_list_resources", cmdb_list_resources, "列出资源，可按资源类型过滤"),
]
