import { Outlet } from 'react-router-dom';

import { qiankunWindow } from 'vite-plugin-qiankun/dist/helper';
import { AppSidebar } from '@/components/layout/AppSidebar';
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar';

/**
 * 嵌在门户（qiankun）里时**不显示自带导航**：
 * 菜单统一由 cps-basic-app-front 的菜单目录（sys_menu）定义，
 * 门户左侧导航负责跳转，这里只渲染当前路由对应的页面。
 * 独立访问（没嵌在门户里）时才显示应用自己的图标栏。
 */
// 标志在 window.proxy 上（qiankun 沙箱），直接读 window.__POWERED_BY_QIANKUN__ 会是 undefined
const standalone = !qiankunWindow.__POWERED_BY_QIANKUN__;

export function AppLayout() {
	return (
		<div className="h-screen flex">
			<SidebarProvider>
				{standalone ? <AppSidebar /> : null}
				<SidebarInset className="flex-1 overflow-hidden bg-canvas">
					<Outlet />
				</SidebarInset>
			</SidebarProvider>
		</div>
	);
}
