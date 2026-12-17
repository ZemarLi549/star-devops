import {
	getShadowHost,
	setPortalContainer,
	syncThemeVarsToDocument,
	watchViewportVars,
} from '@/lib/portal-container';
import { applyDarkClass, resolveDark, watchTheme } from '@/lib/theme';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { qiankunWindow, renderWithQiankun } from 'vite-plugin-qiankun/dist/helper';

import './index.css';
import './i18n';
import App from './App.tsx';
import { TooltipProvider } from '@/components/ui/tooltip.tsx';

let root: ReturnType<typeof createRoot> | null = null;
let stopWatchTheme: (() => void) | null = null;
let stopWatchViewport: (() => void) | null = null;

/**
 * 挂载点选择：**优先用子应用自己的 #root**，不要直接用 qiankun 传进来的 container。
 *
 * 原因：qiankun 渲染子应用时，入口 HTML 的 <head> 会被换成假的 <qiankunhead>，
 * 而**子应用的 CSS（Tailwind）就在这个头里**（import-html-entry 会把
 * <link rel=stylesheet> 内联成 <style> 放在里面）。
 * qiankun 传进来的 props.container 是外层 wrapper，React 的
 * `createRoot(container).render()` 会**清空容器里的内容** ——
 * 于是 <qiankunhead> 连同 CSS 一起被删掉，页面就变成「完全没样式」。
 *
 * 渲染到 #root 就只清 #root 自己的内容，CSS 保得住。
 *
 * 注意：独立运行时 document.getElementById('root') 能找到；
 * 嵌在门户（Shadow DOM）时 document 查询**不穿透影子树**，返回 null，
 * 于是落到 qiankun 给的 container —— 它同样在影子树内，行为一致。
 */
function resolveContainer(props: Record<string, unknown>): HTMLElement {
	const own = document.getElementById('root');
	if (own) return own;
	const given = props['container'] as HTMLElement | undefined;
	if (given) return given;
	throw new Error('找不到挂载点：既没有 #root，也没有 qiankun 传入的 container');
}

/**
 * 主题落地。
 *
 * 影子树里 **:root / .dark 都匹配不到任何元素**（documentElement 在影子树之外），
 * 所以深色类必须落在**应用根节点**上，变量才会继承下去。
 * 同时把变量同步到 documentElement，给那些不认 container 参数、
 * 硬往 body 上 portal 的浮层兜底。
 */
function applyTheme(container: HTMLElement): (dark: boolean) => void {
	const host = getShadowHost(container);
	return (dark: boolean) => {
		applyDarkClass(dark, [container, host]);
		// 独立运行时 dark 还要落在 documentElement 上（html/body 才有样式）
		if (!host) document.documentElement.classList.toggle('dark', dark);
		syncThemeVarsToDocument(container);
	};
}

function render(props: Record<string, unknown> = {}) {
	const container = resolveContainer(props);
	// 记录容器：Radix 的浮层（Select/DropdownMenu/Popover/Tooltip/Dialog）默认 portal 到
	// document.body，在 qiankun 的 Shadow DOM 里会丢掉主题变量 → 下拉框透明。
	// 指到本应用的 shadow root，浮层就回到应用内部。
	setPortalContainer(container);

	const apply = applyTheme(container);
	apply(resolveDark());
	// 门户切换主题 / 别的标签页改了选择 → 重新落地
	stopWatchTheme = watchTheme(apply);
	// 应用区（宿主盒子）在视口里的位置/尺寸 → 弹窗按应用区居中，不被门户顶栏压住
	stopWatchViewport = watchViewportVars();

	root = createRoot(container);
	root.render(
		<StrictMode>
			<TooltipProvider>
				<App {...(props as any)} />
			</TooltipProvider>
		</StrictMode>,
	);
}

// 作为 qiankun 子应用挂进宿主（/ai-platform/）；独立跑就直接渲染
if (qiankunWindow.__POWERED_BY_QIANKUN__) {
	renderWithQiankun({
		bootstrap: () => Promise.resolve(),
		mount: (props) => render(props),
		unmount: () => {
			stopWatchTheme?.();
			stopWatchTheme = null;
			stopWatchViewport?.();
			stopWatchViewport = null;
			root?.unmount();
			root = null;
		},
		update: () => Promise.resolve(),
	});
} else {
	render();
}
