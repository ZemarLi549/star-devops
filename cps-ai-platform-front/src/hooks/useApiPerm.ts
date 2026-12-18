import { useCallback, useMemo } from 'react';
import { hasApiPerm, loadApiPerms, type ApiPerm } from '@/lib/apiPerm';

/**
 * 接口级权限（按钮权限）的 React 入口。
 *
 * 用法：
 *   const can = useApiPerm();
 *   {can('GET', '/api/ai/skill') && <Button>删除</Button>}
 *
 * 语义与后端一致：**只有被纳管的接口才拦，没纳管的放行**（见 lib/apiPerm.ts）。
 */
export function useApiPerm(): (method: string, path: string) => boolean {
	const perms = useMemo<ApiPerm[]>(() => loadApiPerms(), []);
	return useCallback(
		(method: string, path: string) => hasApiPerm(perms, method, path),
		[perms],
	);
}

export default useApiPerm;
