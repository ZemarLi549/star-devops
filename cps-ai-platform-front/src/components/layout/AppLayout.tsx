import { Outlet } from 'react-router-dom';

import { qiankunWindow } from 'vite-plugin-qiankun/dist/helper';
import { AppSidebar } from '@/components/layout/AppSidebar';
import { isEmbed } from '@/lib/embed';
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
		// 嵌在门户里时用 h-full（填满 qiankun 给的容器）：
		// 容器高度是 calc(100vh - 57px)，用 h-screen(100vh) 会溢出，
		// 页面被门户的内容区裁掉一半（聊天页尤其明显）。
		// 独立访问时才用 h-screen 占满整屏。
		<div className={standalone ? 'h-screen flex' : 'h-full flex'}>
			<SidebarProvider>
				{standalone && !isEmbed ? <AppSidebar /> : null}
				<SidebarInset className="flex-1 overflow-hidden bg-canvas">
					<Outlet />
				</SidebarInset>
			</SidebarProvider>
		</div>
	);
}
