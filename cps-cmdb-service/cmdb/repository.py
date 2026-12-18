# -*- coding: utf-8 -*-
"""CMDB 数据访问层。

数据分两处：
  - **资源域 → 统一数据湖**（StarRocks，兼容 MySQL 协议；本地用 MySQL 复用）
      - ci_resource  所有资源一张表
      - ci_relation  拓扑关联关系一张表
      - ci_type / ci_dept  字典维表（dept_id 与平台 RBAC 的 auth_department 对齐）
  - **平台 / AI 能力层 → PostgreSQL**
      - aiops_resource：auth_*（RBAC）
      - cmdb_ai       ：cmdb_skill / cmdb_plugin / cmdb_ai_grant ...

星型模型：资源查询全部打到数据湖，平台自己的库只管 RBAC 与 AI 能力。
"""
import json
import re
import threading

# ------------------------------------------------------------------ 连接

# 连接按**线程**隔离：MCP Server 跑在 uvicorn 线程里，
# 与 Tornado 线程共用同一个 oracledb 连接会互相干扰（DPY-4011 连接被关闭）
_CONN_CACHE = threading.local()


def get_conn(app_config):
    """平台 / AI 能力层的连接（同一线程内复用）。"""
    ds = app_config.get("datasource", {})
    dialect = (ds.get("dialect") or "mysql").lower()
    key = (dialect, ds.get("url"), ds.get("username"))
    cache = getattr(_CONN_CACHE, "conns", None)
    if cache is None:
        cache = _CONN_CACHE.conns = {}
    conn = cache.get(key)
    if conn is not None:
        return conn
    if dialect in ("postgres", "postgresql", "pg"):
        import psycopg2
        import psycopg2.extras
        conn = psycopg2.connect(host=ds.get("host", "127.0.0.1"),
                                 port=int(ds.get("port", 5432)),
                                 user=ds.get("username", "postgres"),
                                 password=ds.get("password", ""),
                                 dbname=ds.get("database", "aiops_resource"),
                                 connect_timeout=10)
        conn.autocommit = True
    elif dialect == "mysql":
        import pymysql
        conn = pymysql.connect(host=ds.get("host", "127.0.0.1"),
                               port=int(ds.get("port", 3306)),
                               user=ds.get("username", "root"),
                               password=ds.get("password", ""),
                               database=ds.get("database", "aiops_resource"),
                               charset="utf8mb4",
                               cursorclass=pymysql.cursors.DictCursor,
                               autocommit=True)
    else:
        import oracledb
        conn = oracledb.connect(user=ds.get("username", "auth"),
                                password=ds.get("password", "auth"),
                                dsn=ds.get("dsn", "127.0.0.1:1521/AIOPS_RESOURCE"))
        conn.autocommit = True
    cache[key] = conn
    return conn


def get_lake_conn(app_config):
    """统一数据湖的连接。

    生产是 StarRocks（9030 端口，兼容 MySQL 协议），本地用 MySQL 复用，
    所以这里统一用 pymysql 走 MySQL 协议。
    """
    ds = app_config.get("lake") or app_config.get("datasource") or {}
    dialect = (ds.get("dialect") or "starrocks").lower()
    key = ("lake", dialect, ds.get("host"), ds.get("port"), ds.get("database"))
    cache = getattr(_CONN_CACHE, "conns", None)
    if cache is None:
        cache = _CONN_CACHE.conns = {}
    conn = cache.get(key)
    if conn is not None:
        return conn
    if dialect in ("postgres", "postgresql", "pg"):
        import psycopg2
        conn = psycopg2.connect(host=ds.get("host", "127.0.0.1"),
                                 port=int(ds.get("port", 5432)),
                                 user=ds.get("username", "postgres"),
                                 password=ds.get("password", ""),
                                 dbname=ds.get("database", "cmdb_lake"),
                                 connect_timeout=10)
        conn.autocommit = True
    else:
        import pymysql
        conn = pymysql.connect(host=ds.get("host", "127.0.0.1"),
                               port=int(ds.get("port", 3306)),
                               user=ds.get("username", "root"),
                               password=ds.get("password", ""),
                               database=ds.get("database", "cmdb_lake"),
                               charset="utf8mb4",
                               cursorclass=pymysql.cursors.DictCursor,
                               autocommit=True)
    cache[key] = conn
    return conn


def _dialect(app_config):
    return (app_config.get("datasource", {}).get("dialect") or "mysql").lower()


def _keep_alive(conn):
    """MySQL 连接可能被服务端超时断开（wait_timeout），用之前先 ping 一下。

    pymysql 的 ping(reconnect=True) 会在连接已死时自动重连；
    不做的话长空闲后的第一个查询会抛 InterfaceError: (0, '')。
    """
    if _dialect_from_conn(conn) != "mysql":
        return
    try:
        conn.ping(reconnect=True)
    except Exception:
        pass


def query(conn, sql, params=()):
    """执行查询，统一返回 list[dict]。"""
    dialect = _dialect_from_conn(conn)
    _keep_alive(conn)
    if dialect == "mysql":
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [c[0].lower() for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def get_ai_conn(app_config):
    """AI 能力库的连接（PostgreSQL cmdb_ai）。

    资源库（cmdb_ci / cmdb_ci_rel / cmdb_dept ...）与平台 RBAC（auth_*）
    走 datasource；AI 能力层（skill / mcp / plugin / grant / feishu_*）
    走 cmdb_ai，框架实体（agents / sessions / messages ...）由 AgentScope 的
    AsyncSQLAlchemyStorage 直接连同一个 cmdb_ai 库。
    """
    ds = app_config.get("ai-datasource") or {}
    if not ds:
        raise RuntimeError("缺少 ai-datasource 配置")
    dialect = (ds.get("dialect") or "postgres").lower()
    key = (dialect, ds.get("host"), ds.get("database"))
    cache = getattr(_CONN_CACHE, "conns", None)
    if cache is None:
        cache = _CONN_CACHE.conns = {}
    conn = cache.get(key)
    if conn is not None:
        return conn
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


def _dialect_from_conn(conn):
    mod = conn.__class__.__module__ or ""
    if mod.startswith("psycopg2"):
        return "postgres"
    if mod.startswith("pymysql"):
        return "mysql"
    return "oracle"


def execute(conn, sql, params=()):
    dialect = _dialect_from_conn(conn)
    if dialect == "mysql":
        with conn.cursor() as cur:
            cur.execute(sql, params)
            conn.commit()
        return
    with conn.cursor() as cur:
        cur.execute(sql, params)


def _rows(conn, sql, params=()):
    """内部查询：统一用 %s 占位符。

    MySQL 直接传序列；Oracle 转成命名绑定（:p1 / :p2 ...），
    命名绑定要求参数按出现顺序一一对应，所以这里按下标顺序替换。
    """
    if _dialect_from_conn(conn) in ("mysql", "postgres"):
        return query(conn, sql, params)
    counter = {"i": 0}

    def repl(_m):
        counter["i"] += 1
        return ":p%d" % counter["i"]

    converted = re.sub(r"%s", repl, sql)
    named = {"p%d" % (i + 1): v for i, v in enumerate(params)}
    return query(conn, converted, named)


def _execute(conn, sql, params=()):
    """执行 INSERT / UPDATE / DELETE。

    SQL 里用 %s 占位（按顺序），参数是序列。
    （与 cps-ai-platform 的 repository 保持同一套写法。）
    """
    if params is None:
        params = []
    vals = list(params)
    if _dialect_from_conn(conn) in ("mysql", "postgres"):
        with conn.cursor() as cur:
            cur.execute(sql, vals)
            conn.commit()
        return
    named = {"p%d" % (i + 1): v for i, v in enumerate(vals)}
    with conn.cursor() as cur:
        cur.execute(sql, named)


# ------------------------------------------------------------------ 查询

TYPE_NAME_SQL = """
SELECT t.type_code, t.type_name, t.icon, t.sort_num,
       (SELECT COUNT(*) FROM ci_resource c WHERE c.type_code = t.type_code) AS ci_count
  FROM ci_type t
 ORDER BY t.sort_num
"""


def list_ci_types(conn):
    return _rows(conn, TYPE_NAME_SQL)


DEPT_TREE_SQL = """
SELECT d.dept_id, d.dept_code, d.dept_name, d.parent_id, d.dept_path, d.path_name, d.sort_num,
       (SELECT COUNT(*) FROM ci_resource c WHERE c.dept_id = d.dept_id) AS ci_count
  FROM ci_dept d
 ORDER BY d.dept_path, d.sort_num
"""


def list_dept_tree(conn):
    rows = _rows(conn, DEPT_TREE_SQL)
    nodes = {}
    order = []
    for r in rows:
        node = dict(r)
        node["child"] = []
        nodes[node["dept_id"]] = node
        order.append(node)
    roots = []
    for node in order:
        parent = nodes.get(node["parent_id"])
        if parent is not None:
            parent["child"].append(node)
        else:
            roots.append(node)
    return roots


CI_SELECT = """
SELECT c.ci_id, c.type_code, t.type_name, c.ci_code, c.ci_name, c.status,
       c.maintainer_a, c.maintainer_b, c.dept_id, d.dept_name, c.dept_path, d.path_name,
       c.project_name, c.ip, c.attr_data, c.source_system, c.create_time, c.modify_time
  FROM ci_resource c
  LEFT JOIN ci_type t ON t.type_code = c.type_code
  LEFT JOIN ci_dept d ON d.dept_id = c.dept_id
"""


def list_ci(conn, type_code=None, dept_id=None, keyword=None, maintainer=None,
            page_no=1, page_size=20, scope=None):
    where, params = ["1 = 1"], []
    if scope is not None:
        clause, sparams = _scope_where(scope, "c")
        where.append(clause)
        params += sparams
    if type_code:
        where.append("c.type_code = %s")
        params.append(type_code)
    if dept_id:
        # 含子部门：按部门路径前缀匹配
        where.append("(c.dept_id = %s OR c.dept_path IN (SELECT dept_path FROM ci_dept WHERE dept_id = %s))")
        params.extend([dept_id, dept_id])
    if keyword:
        where.append("(c.ci_name LIKE %s OR c.ci_code LIKE %s OR c.ip LIKE %s)")
        params.extend(["%%%s%%" % keyword] * 3)
    if maintainer:
        where.append("(c.maintainer_a = %s OR c.maintainer_b = %s)")
        params.extend([maintainer, maintainer])
    cond = " AND ".join(where)

    total_rows = _rows(conn, "SELECT COUNT(*) AS total FROM ci_resource c WHERE " + cond, params)
    total = int(total_rows[0]["total"]) if total_rows else 0

    offset = (page_no - 1) * page_size
    page_sql = CI_SELECT + " WHERE " + cond + " ORDER BY c.type_code, c.ci_id"
    if _dialect_from_conn(conn) in ("mysql", "postgres"):
        page_sql += " LIMIT %s OFFSET %s"
        rows = _rows(conn, page_sql, params + [page_size, offset])
    else:
        page_sql = "SELECT * FROM ( SELECT t0.*, ROWNUM AS rn FROM ( " + page_sql + " ) t0 WHERE ROWNUM <= %s ) WHERE rn > %s"
        rows = _rows(conn, page_sql, params + [offset + page_size, offset])
    for r in rows:
        r["attr_data"] = _parse_json(r.get("attr_data"))
    return {"records": rows, "total": total, "pageNo": page_no, "pageSize": page_size}


def _read_text(value):
    """把 CLOB / bytes 读成字符串。"""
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
    """解析 JSON 字段。Oracle 的 CLOB 取回来是 LOB 对象，要先读成字符串。"""
    if not value:
        return {}
    if isinstance(value, (dict, list)):
        return value
    # Oracle CLOB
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


def get_ci_detail(conn, ci_id, scope=None):
    clause, sparams = _scope_where(scope, "c")
    rows = _rows(conn, CI_SELECT + " WHERE c.ci_id = %s AND " + clause, [ci_id] + sparams)
    if not rows:
        return None
    detail = rows[0]
    detail["attr_data"] = _parse_json(detail.get("attr_data"))
    detail["relations"] = list_relations(conn, ci_id)
    return detail


RELATION_SELECT = """
SELECT r.id, r.from_ci_id, r.rel_code, r.rel_name,
       r.to_ci_id, c.ci_code AS to_ci_code, c.ci_name AS to_ci_name,
       c.type_code AS to_type_code, t.type_name AS to_type_name,
       c.maintainer_a AS to_maintainer_a, c.maintainer_b AS to_maintainer_b,
       c.dept_id AS to_dept_id, c.dept_path AS to_dept_path, c.status AS to_status, c.ip AS to_ip
  FROM ci_relation r
  LEFT JOIN ci_resource c ON c.ci_id = r.to_ci_id
  LEFT JOIN ci_type t ON t.type_code = c.type_code
"""


def list_relations(conn, ci_id):
    return _relations_by(conn, ci_id)


def _relations_by(conn, from_ci_id, rel_codes=None):
    """按起点资源查关系，可按关系类型过滤。"""
    where = "WHERE r.from_ci_id = %s"
    params = [from_ci_id]
    if rel_codes:
        where += " AND r.rel_code IN (%s)" % ", ".join(["%s"] * len(rel_codes))
        params += list(rel_codes)
    return _rows(conn, RELATION_SELECT + " " + where + " ORDER BY r.id", params)


# 拓扑层级：应用 → 中间层（数据库/中间件/负载均衡）→ 虚拟机 → 物理机
TOPO_LAYERS = [
    {"rel_codes": ["APP_DB", "APP_MIDDLE", "APP_LB"], "depth": 1},
    {"rel_codes": ["DB_VM", "MIDDLE_VM", "LB_VM"], "depth": 2},
    {"rel_codes": ["VM_PHYSICAL"], "depth": 3},
]


def build_topo(conn, ci_id, template_id=None):
    """构建某个资源的拓扑：按关系层级向下展开。"""
    nodes = {}
    edges = []
    seen_edges = set()

    def add_node(ci):
        nid = ci["ci_id"]
        if nid not in nodes:
            nodes[nid] = {
                "ci_id": nid, "ci_code": ci.get("ci_code"), "ci_name": ci.get("ci_name"),
                "type_code": ci.get("type_code"), "type_name": ci.get("type_name"),
                "status": ci.get("status"), "maintainer_a": ci.get("maintainer_a"),
                "maintainer_b": ci.get("maintainer_b"), "dept_path": ci.get("dept_path"),
                "ip": ci.get("ip"), "depth": ci.get("depth", 0),
            }
        return nid

    def add_rel_node(r, depth):
        """关系行里的目标资源，字段带 to_ 前缀。"""
        nid = r["to_ci_id"]
        if nid not in nodes:
            nodes[nid] = {
                "ci_id": nid, "ci_code": r.get("to_ci_code"), "ci_name": r.get("to_ci_name"),
                "type_code": r.get("to_type_code"), "type_name": r.get("to_type_name"),
                "status": r.get("to_status"), "maintainer_a": r.get("to_maintainer_a"),
                "maintainer_b": r.get("to_maintainer_b"), "dept_path": r.get("to_dept_path"),
                "ip": r.get("to_ip"), "depth": depth,
            }
        return nid

    root = _rows(conn, CI_SELECT + " WHERE c.ci_id = %s", [ci_id])
    if not root:
        return {"nodes": [], "edges": []}
    add_node(dict(root[0], depth=0))

    frontier = [ci_id]
    for layer in TOPO_LAYERS:
        rel_codes = layer.get("rel_codes") or []
        depth = int(layer.get("depth") or 1)
        if not rel_codes:
            continue
        next_frontier = []
        for fid in frontier:
            rows = _relations_by(conn, fid, rel_codes)
            for r in rows:
                key = (r["from_ci_id"], r["rel_code"], r["to_ci_id"])
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({
                        "from": r["from_ci_id"], "to": r["to_ci_id"],
                        "rel_code": r["rel_code"], "rel_name": r["rel_name"],
                    })
                add_rel_node(r, depth)
                next_frontier.append(r["to_ci_id"])
        frontier = next_frontier
        if not frontier:
            break

    return {"nodes": list(nodes.values()), "edges": edges}


def build_app_topo(conn, ci_id, max_nodes=300):
    """整个应用的拓扑：从应用出发，把它牵出的所有资源与关系一次拉齐。

    与 build_topo 的区别：不按固定层级截断，而是**广度优先走到底**，
    拿到应用 → 数据库/中间件/负载均衡 → 虚拟机 → 物理机 的完整一张图。
    """
    root = _rows(conn, CI_SELECT + " WHERE c.ci_id = %s", [ci_id])
    if not root:
        return {"nodes": [], "edges": []}

    nodes = {}
    edges = []
    seen_edges = set()

    def add_node(row, depth):
        nid = row["ci_id"]
        if nid not in nodes:
            nodes[nid] = {
                "ci_id": nid, "ci_code": row.get("ci_code"), "ci_name": row.get("ci_name"),
                "type_code": row.get("type_code"), "type_name": row.get("type_name"),
                "status": row.get("status"), "maintainer_a": row.get("maintainer_a"),
                "maintainer_b": row.get("maintainer_b"), "dept_path": row.get("dept_path"),
                "ip": row.get("ip"), "depth": depth,
            }
        return nid

    add_node(dict(root[0], depth=0), 0)

    frontier = [ci_id]
    depth = 0
    while frontier and len(nodes) < max_nodes:
        depth += 1
        next_frontier = []
        for fid in frontier:
            for r in _relations_by(conn, fid):
                key = (r["from_ci_id"], r["rel_code"], r["to_ci_id"])
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({
                        "from": r["from_ci_id"], "to": r["to_ci_id"],
                        "rel_code": r["rel_code"], "rel_name": r["rel_name"],
                    })
                add_node({
                    "ci_id": r["to_ci_id"], "ci_code": r.get("to_ci_code"),
                    "ci_name": r.get("to_ci_name"), "type_code": r.get("to_type_code"),
                    "type_name": r.get("to_type_name"), "status": r.get("to_status"),
                    "maintainer_a": r.get("to_maintainer_a"),
                    "maintainer_b": r.get("to_maintainer_b"),
                    "dept_path": r.get("to_dept_path"), "ip": r.get("to_ip"),
                }, depth)
                if r["to_ci_id"] not in next_frontier:
                    next_frontier.append(r["to_ci_id"])
        frontier = next_frontier

    # 只保留两端都在图里的边
    edges = [e for e in edges if e["from"] in nodes and e["to"] in nodes]
    return {"nodes": list(nodes.values()), "edges": edges}


def stat_my(conn, account):
    """个人资源统计：主岗 / 备岗，按资源类型聚合。"""
    rows = _rows(conn, """
SELECT c.type_code, t.type_name, t.icon,
       SUM(CASE WHEN c.maintainer_a = %s THEN 1 ELSE 0 END) AS main_count,
       SUM(CASE WHEN c.maintainer_b = %s THEN 1 ELSE 0 END) AS backup_count,
       COUNT(*) AS total_count
  FROM ci_resource c
  LEFT JOIN ci_type t ON t.type_code = c.type_code
 WHERE c.maintainer_a = %s OR c.maintainer_b = %s
 GROUP BY c.type_code, t.type_name, t.icon, t.sort_num
 ORDER BY t.sort_num
""", [account, account, account, account])
    main_total = sum(int(r["main_count"] or 0) for r in rows)
    backup_total = sum(int(r["backup_count"] or 0) for r in rows)
    return {
        "account": account,
        "mainTotal": main_total,
        "backupTotal": backup_total,
        "items": [{
            "typeCode": r["type_code"], "typeName": r["type_name"], "icon": r["icon"],
            "mainCount": int(r["main_count"] or 0),
            "backupCount": int(r["backup_count"] or 0),
            "totalCount": int(r["total_count"] or 0),
        } for r in rows],
    }


def stat_dept(conn, dept_id=None, scope=None):
    """部门资源统计：按类型聚合 + 部门明细。

    这里有**两个过滤条件**：部门（可选，指定看哪个部门）和数据范围（scope）。
    两个条件各带自己的 SQL 参数，必须分开装、**按出现顺序**传给驱动 ——
    之前把 scope 的参数覆盖成了部门的参数，导致：
      - 不传 deptId 时参数个数不足 → pymysql "not enough arguments for format string"
        → 接口 500 → **部门资源统计页面整片空白**（超管碰巧没事，
          因为超管的 scope 子句没有占位符）；
      - 传 deptId 时参数顺序错位 → 统计结果不对。
    """
    scope_clause, scope_params = _scope_where(scope, "c")
    dept_params = []
    if dept_id:
        dept_rows = _rows(conn, "SELECT dept_id, dept_name, dept_path, path_name, parent_id "
                                "FROM ci_dept WHERE dept_id = %s", [dept_id])
        if not dept_rows:
            return {"dept": None, "items": [], "total": 0, "subDepts": []}
        dept = dict(dept_rows[0])
        path = dept["dept_path"]
        dept_clause = "(c.dept_path = %s OR c.dept_path LIKE %s)"
        dept_params = [path, path + "/%"]
    else:
        dept = None
        dept_clause = "1 = 1"

    where = dept_clause + " AND (" + scope_clause + ")"
    params = dept_params + scope_params

    rows = _rows(conn, """
SELECT c.type_code, t.type_name, t.icon, COUNT(*) AS total_count
  FROM ci_resource c
  LEFT JOIN ci_type t ON t.type_code = c.type_code
 WHERE """ + where + """
 GROUP BY c.type_code, t.type_name, t.icon, t.sort_num
 ORDER BY t.sort_num
""", params)

    total_rows = _rows(conn, "SELECT COUNT(*) AS total FROM ci_resource c WHERE " + where, params)
    total = int(total_rows[0]["total"]) if total_rows else 0

    sub_rows = _rows(conn, """
SELECT d.dept_id, d.dept_name, d.dept_path, d.path_name, COUNT(c.ci_id) AS total_count
  FROM ci_dept d
  LEFT JOIN ci_resource c ON c.dept_path = d.dept_path
 WHERE """ + dept_clause.replace("c.", "d.") + """
 GROUP BY d.dept_id, d.dept_name, d.dept_path, d.path_name
 ORDER BY d.dept_path
""", dept_params)

    return {
        "dept": dept,
        "total": total,
        "items": [{
            "typeCode": r["type_code"], "typeName": r["type_name"], "icon": r["icon"],
            "totalCount": int(r["total_count"] or 0),
        } for r in rows],
        "subDepts": [{
            "deptId": r["dept_id"], "deptName": r["dept_name"], "deptPath": r["dept_path"],
            "pathName": r["path_name"], "totalCount": int(r["total_count"] or 0),
        } for r in sub_rows],
    }


def search_ci(conn, keyword, scope=None):
    if not keyword:
        return []
    clause, sparams = _scope_where(scope, "c")
    rows = _rows(conn, CI_SELECT + """
 WHERE (c.ci_name LIKE %s OR c.ci_code LIKE %s OR c.ip LIKE %s) AND (""" + clause + """)
 ORDER BY c.type_code, c.ci_id
""", ["%%%s%%" % keyword] * 3 + sparams)
    for r in rows:
        r["attr_data"] = _parse_json(r.get("attr_data"))
    return rows


def list_granted_tools(conn, account=None, dept_ids=None, role_ids=None):
    """按授权下放表算出该用户可用的插件（工具）集合。

    AgentScope 的 extra_agent_tools 工厂思路：**没授权的工具连 schema 都不给模型**，
    模型想调也调不到。这里返回 target_code 集合。

    返回 (granted_codes, has_any_grant)
      - has_any_grant=False 表示该用户一条授权都没有，调用方按默认策略处理
    """
    clauses, params = [], []
    if account:
        clauses.append("(g.subject_type = 'user' AND g.subject_id = %s)")
        params.append(account)
    if dept_ids:
        marks = ", ".join(["%s"] * len(dept_ids))
        clauses.append("(g.subject_type = 'dept' AND g.subject_id IN (%s))" % marks)
        params.extend([str(d) for d in dept_ids])
    if role_ids:
        marks = ", ".join(["%s"] * len(role_ids))
        clauses.append("(g.subject_type = 'role' AND g.subject_id IN (%s))" % marks)
        params.extend([str(r) for r in role_ids])
    if not clauses:
        return set(), False

    # 该主体是否**完全没有任何**授权记录：
    #   - 有记录 -> 只给被授权的工具（未授权的连 schema 都不进模型）
    #   - 无记录 -> 调用方按默认策略（基础只读工具）处理
    any_rows = _rows(conn, "SELECT COUNT(*) AS c FROM cmdb_ai_grant g WHERE ("
                            + " OR ".join(clauses) + ")", params)
    has_grant = bool(any_rows) and int(any_rows[0].get("c") or 0) > 0

    rows = _rows(conn, "SELECT DISTINCT g.target_code FROM cmdb_ai_grant g "
                        "WHERE g.target_type = 'plugin' AND (" + " OR ".join(clauses) + ")", params)
    granted = {r["target_code"] for r in rows if r.get("target_code")}
    return granted, has_grant


# ------------------------------------------------------------------ 数据范围

def current_config():
    """给 ai_tools 用的便捷入口（延迟导入避免循环依赖）。"""
    from cmdb import config as cfg
    return cfg.get_config()


def _scope_where(scope, alias="c"):
    """按 scope 生成 SQL 片段与参数。

    scope 为 None 时不做限制（内部调用）；ai_tools 传入的 scope 已由上层构造。
    """
    if scope is None:
        return "1 = 1", []
    s = scope.scope
    if s == "all":
        return "1 = 1", []
    if s in ("dept", "dept_sub") and scope.dept_paths:
        clauses, params = [], []
        for path in scope.dept_paths:
            if s == "dept":
                clauses.append("%s.dept_path = %%s" % alias)
                params.append(path)
            else:
                clauses.append("(%s.dept_path = %%s OR %s.dept_path LIKE %%s)" % (alias, alias))
                params.extend([path, path + "/%"])
        return "(" + " OR ".join(clauses) + ")", params
    if scope.account:
        return ("(%s.maintainer_a = %%s OR %s.maintainer_b = %%s)" % (alias, alias),
                [scope.account, scope.account])
    return "1 = 0", []


def _scope_clause_params(scope):
    """给 _rows 用的：返回 (SQL 片段, 参数列表)。"""
    return _scope_where(scope)


def allowed_ci_ids(conn, scope):
    """scope 可见的资源 id 集合。"""
    where, params = _scope_where(scope)
    rows = _rows(conn, "SELECT c.ci_id FROM ci_resource c WHERE " + where, params)
    return {r["ci_id"] for r in rows}


def filter_by_scope(rows, scope):
    """对已经查出来的资源行做内存过滤（scope 越界的不返回）。"""
    if scope is None or scope.scope == "all":
        return rows
    conn = get_lake_conn(current_config())
    allowed = allowed_ci_ids(conn, scope)
    return [r for r in rows if r.get("ci_id") in allowed]


def filter_stat_by_scope(conn, stat, scope):
    """把统计结果按 scope 重算（部门/个人维度都要收敛）。"""
    if scope is None or scope.scope == "all":
        return stat
    where, params = _scope_where(scope)
    total = _rows(conn, "SELECT COUNT(*) AS total FROM ci_resource c WHERE " + where, params)
    stat = dict(stat)
    stat["total"] = int(total[0]["total"]) if total else 0
    stat["items"] = [i for i in (stat.get("items") or [])]
    stat["scope"] = scope.scope
    return stat
