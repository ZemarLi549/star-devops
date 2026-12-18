"""接口级授权（按 method + path）—— AI 能力平台侧。

（与 cps-cmdb-service/cmdb/permissions.py 同一份逻辑：两个服务都连平台的
RBAC 库 aiops_resource，判定规则必须一致，否则会出现「前端放行、后端 403」。）

授权模型的**定义**全在 auth-all 的 PostgreSQL `aiops_resource` 里：

    用户 --auth_user_role / auth_department_role--> 角色
    角色 --auth_role_menu--> 菜单
    菜单 --auth_menu_resource--> (method, path) 接口权限点

也就是说「菜单 → 它背后的接口路径」这张映射表**本来就存在**，
不需要新建表、不需要把授权下沉到网关。

这里只做**执行**，不做定义：

  - 网关（APISIX）只负责**认证**（JWT 验签 + 登出黑名单 + 身份注入），不参与授权；
  - 后端本来就连着同一个 PG 库，直接查这四张表 —— **零额外网络跳、零新增故障域**；
  - 后端自己判 ⇒ **绕过网关直连端口也照样拦得住**（纵深防御）。

两条落地规则（避免一上线就把没配规则的接口全打挂）：

  1. 只有**纳管**的 path（`auth_menu_resource` 里存在规则的）才强制校验；
     没纳管的一律放行 —— 否则没配按钮权限的接口会被全量 403。
     纳管范围由 `auth_menu_resource` 决定，逐个模块补齐即可。
  2. 超管（`auth_role.issuperadmin`）放行全部。
"""

import time

# 缓存：权限表变动不频繁，60 秒足够；避免每个请求都查库。
# 键分别是「全局纳管表」和「(user_id, workspace_id) 的允许集合」。
_CACHE_TTL = 60.0
_managed_cache = {"at": 0.0, "value": None}
_allowed_cache = {}


def _now():
    return time.time()


def _rows(conn, sql, params=()):
    """本地版查询（与 repository._rows 同构，避免循环 import）。"""
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description] if cur.description else []
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        try:
            cur.close()
        except Exception:
            pass


def normalize_path(path):
    """把路径里的纯数字段去掉，用来对齐权限表里「不带 id」的写法。

    权限表里配的是 `/api/cmdb/ci/relations`，
    而实际调用是 `/api/cmdb/ci/123/relations` —— 去掉数字段后两者一致。
    """
    if not path:
        return ""
    parts = [p for p in path.split("/") if p]
    return "/" + "/".join(p for p in parts if not p.isdigit())


def path_matches(rule_path, actual_path):
    """权限表里的一条 path 是否覆盖实际请求。

    - `/*` 结尾 = 前缀通配（如 `/auth/deleteShortcutMenu/*`）
    - 其余按「去掉数字段后相等」匹配
    """
    if not rule_path:
        return False
    if rule_path.endswith("/*"):
        return actual_path.startswith(rule_path[:-1])
    if rule_path == actual_path:
        return True
    return normalize_path(rule_path) == normalize_path(actual_path)


def effective_roles(conn, user_id, workspace_id=None):
    """用户在某个空间下生效的角色（直接绑定 + 部门继承）。

    口径必须和 auth-all 的 `listEffectiveRoleIdsBySpace` 一致：
    **按工作空间解析** —— 在空间 A 的角色，在空间 B 不生效。
    拿不到 workspace_id 时（内部调用/老客户端）取全部空间的角色并集。
    """
    if user_id is None:
        return []
    rows = []
    # ① 直接绑定
    rows += _rows(
        conn,
        "SELECT ur.role_id, r.role_name, r.issuperadmin, ur.work_space_id "
        "  FROM auth_user_role ur JOIN auth_role r ON r.role_id = ur.role_id "
        " WHERE ur.user_id = %s",
        [user_id],
    )
    # ② 部门继承
    rows += _rows(
        conn,
        "SELECT dr.role_id, r.role_name, r.issuperadmin, dr.work_space_id "
        "  FROM auth_department_role dr "
        "  JOIN auth_role r ON r.role_id = dr.role_id "
        "  JOIN auth_user_department ud ON ud.dept_id = dr.dept_id "
        " WHERE ud.user_id = %s",
        [user_id],
    )
    if workspace_id is not None:
        rows = [r for r in rows if str(r.get("work_space_id")) == str(workspace_id)]
    # 同一角色可能既直接绑定又部门继承，去重
    seen, out = set(), []
    for r in rows:
        rid = r["role_id"]
        if rid in seen:
            continue
        seen.add(rid)
        out.append(r)
    return out


def managed_paths(conn):
    """全局纳管的 (METHOD, PATH) 集合 —— 只有这些 path 会强制校验。"""
    cache = _managed_cache
    if cache["value"] is not None and _now() - cache["at"] < _CACHE_TTL:
        return cache["value"]
    rows = _rows(conn, "SELECT DISTINCT method, path FROM auth_menu_resource")
    value = [((r["method"] or "").upper(), r["path"]) for r in rows]
    cache["at"] = _now()
    cache["value"] = value
    return value


def allowed_paths(conn, role_ids):
    """这些角色允许的 (METHOD, PATH) 集合。"""
    if not role_ids:
        return []
    marks = ",".join(["%s"] * len(role_ids))
    rows = _rows(
        conn,
        "SELECT DISTINCT mr.method, mr.path "
        "  FROM auth_role_menu rm JOIN auth_menu_resource mr ON mr.menu_id = rm.menu_id "
        " WHERE rm.role_id IN (" + marks + ")",
        list(role_ids),
    )
    return [((r["method"] or "").upper(), r["path"]) for r in rows]


def check_permission(conn, method, path, user_id, workspace_id=None):
    """判断这个用户能不能调 (method, path)。

    返回 (allowed, reason)：
      - allowed=True  → 放行
      - allowed=False → 该拒绝（reason 说明原因，便于日志排查）
    """
    # ① **先判超管**：超管角色绑定在 work_space_id=0（= 所有空间），
    #    如果先按空间过滤，超管会被滤掉 → 谁都 403。
    #    auth-all 的 listMenus 也是这个顺序（超管拿全部菜单，不按空间过滤）。
    all_roles = effective_roles(conn, user_id, None)
    if any(r.get("issuperadmin") for r in all_roles):
        return True, "超管"

    # ② 再按工作空间取角色（与 auth-all 的 listEffectiveRoleIdsBySpace 同口径）
    roles = effective_roles(conn, user_id, workspace_id)

    managed = managed_paths(conn)
    method = (method or "GET").upper()
    # 没纳管的 path：放行（保持现状，等按钮权限配齐后再收紧）
    hit = None
    for m, p in managed:
        if m != method:
            continue
        if path_matches(p, path):
            hit = (m, p)
            break
    if hit is None:
        return True, "未纳管的接口（放行）"

    role_ids = [r["role_id"] for r in roles]
    if not role_ids:
        return False, "没有任何角色"

    cache_key = (tuple(sorted(role_ids)), workspace_id)
    cached = _allowed_cache.get(cache_key)
    if cached and _now() - cached["at"] < _CACHE_TTL:
        allowed_list = cached["value"]
    else:
        allowed_list = allowed_paths(conn, role_ids)
        _allowed_cache[cache_key] = {"at": _now(), "value": allowed_list}

    for m, p in allowed_list:
        if m != method:
            continue
        if path_matches(p, path):
            return True, "已授权"

    return False, "无该接口权限（角色 %s）" % role_ids


def clear_cache():
    """改了角色/菜单授权后调一下（改了 DB 直连的场景）。"""
    _managed_cache["at"] = 0.0
    _managed_cache["value"] = None
    _allowed_cache.clear()
