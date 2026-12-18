/**
 * 接口级权限（按钮权限）的前端判定。
 *
 * 数据来源：auth-all 的菜单接口 `/auth/menu` —— 每个菜单节点上带 `resources`
 * （即 `sys_menu_resource` 里的 method + path）。
 * 角色通过 `sys_role_menu` 关联菜单后，就自动获得该菜单下的按钮。
 *
 * 匹配规则与后端（`cps-cmdb-service/cmdb/permissions.py`）**保持一致**，
 * 否则会出现「前端放行、后端 403」或反过来的不一致：
 *   1. 完全相等；
 *   2. 规则以 `/*` 结尾 → 前缀匹配（如 `/auth/deleteShortcutMenu/*`）；
 *   3. 去掉路径里的纯数字段后相等
 *      （权限表写 `/api/cmdb/ci/relations`，实际调用 `/api/cmdb/ci/123/relations`）。
 */

export interface ApiPerm {
  method: string
  path: string
}

/** 去掉路径里的纯数字段，用于对齐「不带 id」的权限写法 */
export function normalizePath(path: string): string {
  if (!path) return ''
  const parts = path.split('/').filter(Boolean)
  return '/' + parts.filter((p) => !/^\d+$/.test(p)).join('/')
}

/** 一条权限规则是否覆盖某个实际请求 */
export function permMatches(rule: ApiPerm, method: string, path: string): boolean {
  if (!rule || !rule.path) return false
  if (rule.method && rule.method.toUpperCase() !== method.toUpperCase()) return false
  if (rule.path.endsWith('/*')) return path.startsWith(rule.path.slice(0, -1))
  if (rule.path === path) return true
  return normalizePath(rule.path) === normalizePath(path)
}

/** 从菜单树里收集所有按钮（递归） */
export function collectApiPerms(menus: any): ApiPerm[] {
  const out: ApiPerm[] = []
  const walk = (nodes: any) => {
    if (!Array.isArray(nodes)) return
    nodes.forEach((n: any) => {
      if (Array.isArray(n?.resources)) {
        n.resources.forEach((r: any) => {
          if (r && r.path) out.push({ method: (r.method || 'GET').toUpperCase(), path: r.path })
        })
      }
      if (n?.children) walk(n.children)
    })
  }
  walk(menus)
  return out
}

/** 只比路径（不比 method）——用来判断「这个 path 到底纳管了没有」 */
export function pathOnlyMatches(rulePath: string, actualPath: string): boolean {
  if (!rulePath) return false
  if (rulePath.endsWith('/*')) return actualPath.startsWith(rulePath.slice(0, -1))
  if (rulePath === actualPath) return true
  return normalizePath(rulePath) === normalizePath(actualPath)
}

/**
 * 判断是否有某个接口的权限。
 *
 * 语义必须和**后端一致**：只有「被纳管」的接口才拦，没纳管的放行
 * （后端：路径在 auth_menu_resource 里有规则才强制校验）。
 *
 * 前端拿不到「全局纳管表」，只有**当前用户已授权的权限点**，所以用这个近似：
 *   - 用户有这个 (method, path)                    → 放行
 *   - 用户有这个 path 的**其它 method**            → 纳管了但这个方法没授权 → 拦
 *   - 用户的权限点里**连这个 path 都没有**          → 没纳管 → 放行
 */
export function hasApiPerm(perms: ApiPerm[] | undefined, method: string, path: string): boolean {
  if (!perms || !perms.length) return true
  const m = (method || 'GET').toUpperCase()
  const hit = perms.filter((p) => permMatches(p, m, path))
  if (hit.length) return true
  // 同一个 path 的其它 method 被授权了 → 说明这个 path 是纳管的，只是这个方法没给
  const samePathOtherMethod = perms.some(
    (p) => p.method.toUpperCase() !== m && pathOnlyMatches(p.path, path),
  )
  return !samePathOtherMethod
}

