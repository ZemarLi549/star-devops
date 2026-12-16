import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { platformApi } from '@/api/platform';

/**
 * 服务入口 / 子应用接入。
 *
 * 展示平台上已接入的子应用（微应用清单）与已接入的能力服务（MCP Server），
 * 相当于底座的「接入总览」。
 */
type Service = {
	title: string;
	desc: string;
	href?: string;
	badge: string;
};

export function PortalPage() {
	const [services, setServices] = useState<Service[]>([]);
	const [mcps, setMcps] = useState<any[]>([]);
	const [loading, setLoading] = useState(false);

	const load = useCallback(async () => {
		setLoading(true);
		try {
			// 微应用清单：宿主下发的 /auth/meta（同源，带平台 token）
			const session = JSON.parse(localStorage.getItem('userinfo') ?? '{}');
			const token = session?.value?.token ?? session?.token;
			let apps: any[] = [];
			if (token) {
				const resp = await fetch('/auth/meta', { headers: { Token: token } });
				if (resp.ok) {
					const body = await resp.json();
					apps = body?.data?.metaList ?? [];
				}
			}
			const mcpList = await platformApi.listMcp();

			setServices([
				...apps.map((a: any) => {
					// 后台下发的 moduleUrl 是 **base64**（auth-all 的历史约定），
					// 直接当 href 用会跳到一串乱码，这里解一下
					const raw = a.moduleUrl ?? '';
					let href = raw;
					try {
						if (/^[A-Za-z0-9+/=]+$/.test(raw) && raw.length > 8) {
							href = atob(raw);
						}
					} catch {
						href = raw;
					}
					return {
						title: a.moduleName,
						desc: href,
						href,
						badge: '子应用',
					};
				}),
				...mcpList.map((m: any) => ({
					title: m.name || m.mcp_code,
					desc: m.url || m.transport,
					// MCP Server 是能力服务、不是页面 —— 不给 href，渲染成纯信息
					href: undefined,
					badge: 'MCP',
				})),
			]);
			setMcps(mcpList);
		} catch (e: any) {
			toast.error(e?.message ?? '加载服务入口失败');
		} finally {
			setLoading(false);
		}
	}, []);

	useEffect(() => {
		load();
	}, [load]);

	return (
		<div className='p-6 space-y-6'>
			<div className='flex items-center justify-between'>
				<div>
					<h1 className='text-xl font-semibold'>服务入口</h1>
					<p className='text-sm text-muted-foreground mt-1'>
						已接入平台的子应用与能力服务（MCP Server）。
					</p>
				</div>
				<Button variant='outline' size='sm' onClick={load}>
					刷新
				</Button>
			</div>

			<div className='grid gap-3 sm:grid-cols-2 lg:grid-cols-3'>
				{services.map((s) => {
					const body = (
						<>
							<div className='flex items-center justify-between'>
								<span className='text-sm font-medium'>{s.title}</span>
								<span className='rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground'>
									{s.badge}
								</span>
							</div>
							<p className='mt-1 text-xs text-muted-foreground break-all'>{s.desc}</p>
						</>
					);
					return s.href ? (
						<a
							key={`${s.badge}-${s.title}`}
							href={s.href}
							target='_blank'
							rel='noreferrer'
							className='rounded-lg border p-4 hover:bg-accent/40 transition-colors'
						>
							{body}
						</a>
					) : (
						<div
							key={`${s.badge}-${s.title}`}
							className='rounded-lg border p-4 opacity-80'
						>
							{body}
						</div>
					);
				})}
				{services.length === 0 && !loading && (
					<p className='text-sm text-muted-foreground'>还没有接入的服务。</p>
				)}
			</div>

			<div>
				<h2 className='text-sm font-medium text-muted-foreground mb-2'>MCP Server</h2>
				<ul className='text-sm space-y-1'>
					{mcps.map((m) => (
						<li key={m.mcp_code} className='flex items-center gap-2'>
							<span className='font-mono text-xs'>{m.mcp_code}</span>
							<span className='text-xs text-muted-foreground'>
								{m.transport} · {m.url}
							</span>
						</li>
					))}
					{mcps.length === 0 && <li className='text-muted-foreground'>暂无</li>}
				</ul>
			</div>
		</div>
	);
}
