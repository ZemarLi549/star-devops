/**
 * 接口级权限（按钮权限）的前端判定 —— AI 能力平台侧。
 *
 * 数据来源：宿主的 localStorage.userinfo.menus —— 门户登录后把菜单树写在里面，
 * 而每个菜单节点上带 `resources`（就是 auth_menu_resource 里的 method + path）。
 * 角色 → 菜单 → 按钮 是同一条链路，所以子应用不用再单独问一次 auth-all。
 *
 * 匹配规则与后端（cps-ai-platform/ai_platform/permissions.py）**保持一致**：
 *   1. 完全相等；
 *   2. 规则以 `/*` 结尾 → 前缀匹配；
 *   3. 去掉路径里的纯数字段后相等
 *      （权限表写 `/api/cmdb/ci/relations`，实际调 `/api/cmdb/ci/123/relations`）。
 *
 * 与后端一致的**纳管语义**：只有「被纳管」的接口才拦，没纳管的放行 ——
 * 后端是「路径在 auth_menu_resource 里有规则才强制校验」，
 * 前端拿不到全局纳管表，用「用户已授权的权限点」近似（见 hasApiPerm 注释）。
 */

export interface ApiPerm {
	method: string;
	path: string;
}

/** 去掉路径里的纯数字段，用于对齐「不带 id」的权限写法 */
export function normalizePath(path: string): string {
	if (!path) return '';
	const parts = path.split('/').filter(Boolean);
	return '/' + parts.filter((p) => !/^\d+$/.test(p)).join('/');
}

/** 只比路径（不比 method） */
export function pathOnlyMatches(rulePath: string, actualPath: string): boolean {
	if (!rulePath) return false;
	if (rulePath.endsWith('/*')) return actualPath.startsWith(rulePath.slice(0, -1));
	if (rulePath === actualPath) return true;
	return normalizePath(rulePath) === normalizePath(actualPath);
}

/** 一条权限规则是否覆盖某个实际请求 */
export function permMatches(rule: ApiPerm, method: string, path: string): boolean {
	if (!rule || !rule.path) return false;
	if (rule.method && rule.method.toUpperCase() !== method.toUpperCase()) return false;
	return pathOnlyMatches(rule.path, path);
}

/** 从菜单树里收集所有按钮（递归） */
export function collectApiPerms(menus: unknown): ApiPerm[] {
	const out: ApiPerm[] = [];
	const walk = (nodes: unknown) => {
		if (!Array.isArray(nodes)) return;
		nodes.forEach((n: any) => {
			if (Array.isArray(n?.resources)) {
				n.resources.forEach((r: any) => {
					if (r && r.path) out.push({ method: (r.method || 'GET').toUpperCase(), path: r.path });
				});
			}
			if (n?.children) walk(n.children);
		});
	};
	walk(menus);
	return out;
}

/** 从宿主的 localStorage 里取当前用户的接口权限 */
export function loadApiPerms(): ApiPerm[] {
	try {
		const raw = window.localStorage.getItem('userinfo');
		if (!raw) return [];
		const envelope = JSON.parse(raw);
		const value = envelope?.value && typeof envelope.value === 'object' ? envelope.value : envelope;
		return collectApiPerms(value?.menus);
	} catch {
		return [];
	}
}

/**
 * 判断是否有某个接口的权限。
 *
 * 语义必须和**后端一致**：只有「被纳管」的接口才拦，没纳管的放行。
 * 前端拿不到「全局纳管表」，只有当前用户已授权的权限点，所以用这个近似：
 *   - 用户有这个 (method, path)             → 放行
 *   - 用户有这个 path 的**其它 method**     → 纳管了但这个方法没授权 → 拦
 *   - 用户的权限点里**连这个 path 都没有** → 没纳管 → 放行
 */
export function hasApiPerm(perms: ApiPerm[] | undefined, method: string, path: string): boolean {
	if (!perms || !perms.length) return true;
	const m = (method || 'GET').toUpperCase();
	if (perms.some((p) => permMatches(p, m, path))) return true;
	const samePathOtherMethod = perms.some(
		(p) => p.method.toUpperCase() !== m && pathOnlyMatches(p.path, path),
	);
	return !samePathOtherMethod;
}
