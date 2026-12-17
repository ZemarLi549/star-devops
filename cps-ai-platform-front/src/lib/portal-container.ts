/**
 * 浮层（Radix Portal）的挂载容器 + 主题变量兜底。
 *
 * 为什么需要它：
 * Radix 的 Select / DropdownMenu / Popover / Tooltip / Dialog 默认把内容
 * **portal 到 document.body**。但在 qiankun 里，本应用的 CSS 与主题变量
 * 都在 **Shadow DOM**（strictStyleIsolation）内部，portal 到 body 之后：
 *   - 主题变量（--popover / --card / --border …）取不到 → **下拉框全透明**；
 *   - 应用自己的类名样式也匹配不上。
 *
 * 所以把 portal 的容器指到「本应用所在的 shadow root」：
 * 浮层回到应用内部 → 变量和样式都在 ✓。
 * 独立运行（没有 shadow root）时用 document.body，行为不变。
 */
let container: HTMLElement | ShadowRoot | null = null;
/** 影子宿主（qiankun 挂在门户里的那个 wrapper div）；独立运行时为 null */
let shadowHost: Element | null = null;

/** 判断是不是 ShadowRoot */
function isShadowRoot(node: unknown): node is ShadowRoot {
	return typeof ShadowRoot !== 'undefined' && node instanceof ShadowRoot;
}

/**
 * 应用挂载时调用，记录自己所在的容器。
 *
 * ⚠️ 传进来的通常是**普通元素**（qiankun 给的 container / 自己的 #root），
 * 而它其实活在 Shadow DOM 里 —— 必须用 `getRootNode()` 往上找，
 * 否则浮层会被挂到 document.body（拿不到变量 → 透明）。
 */
export function setPortalContainer(node: HTMLElement | ShadowRoot | null): void {
	if (!node) {
		container = null;
		shadowHost = null;
		return;
	}
	if (isShadowRoot(node)) {
		container = node;
		shadowHost = node.host;
		return;
	}
	const root = typeof node.getRootNode === 'function' ? node.getRootNode() : null;
	if (isShadowRoot(root)) {
		container = root;
		shadowHost = root.host;
	} else {
		container = node;
		shadowHost = null;
	}
}

/** 浮层该挂到哪里 */
export function getPortalContainer(): HTMLElement | DocumentFragment {
	// 只有跑在 Shadow DOM 里才把浮层挂回应用内部；
	// 独立运行仍用 document.body（原来的行为，避免被 overflow:hidden 裁掉）。
	if (isShadowRoot(container)) {
		return container;
	}
	return document.body;
}

/** 应用是否跑在 qiankun 的 Shadow DOM 里 */
export function isInShadowDom(): boolean {
	return isShadowRoot(container);
}

/**
 * 取影子宿主元素（qiankun 挂在门户里的那个 wrapper div）。
 * 没有影子树时返回 null（独立运行）。
 */
export function getShadowHost(node?: Element | null): Element | null {
	if (node) {
		const root = typeof node.getRootNode === 'function' ? node.getRootNode() : null;
		return isShadowRoot(root) ? root.host : null;
	}
	return shadowHost;
}

/**
 * 把主题变量同步到文档根（document.documentElement）。
 *
 * 兜底：万一某个浮层还是被 portal 到了 document.body（Radix 默认行为），
 * 它在文档根下面，拿不到 shadow root 里的 --popover / --card / --border …，
 * 结果就是**下拉框、弹窗全透明**（背景变量取不到 → background 变成 transparent）。
 * 把同一批变量也写到文档根上，body 下的浮层就能正常显示颜色。
 *
 * 读的是**影子树内元素**的 computed style：变量写在 :host 上，靠继承下来，
 * 从影子树内取值才是解析后的最终值（读宿主元素拿不到子树里 .dark 覆盖后的值）。
 *
 * 只同步**变量**，不同步规则 —— Tailwind 的 preflight 之类不会泄漏到门户。
 */
const THEME_VARS = [
	'--background', '--foreground', '--card', '--card-foreground', '--popover',
	'--popover-foreground', '--primary', '--primary-foreground', '--secondary',
	'--secondary-foreground', '--muted', '--muted-foreground', '--accent',
	'--accent-foreground', '--destructive', '--border', '--input', '--ring',
	'--canvas', '--radius', '--radius-sm', '--radius-md', '--radius-lg', '--radius-xl',
	'--radius-2xl', '--radius-3xl', '--radius-4xl',
];

export function syncThemeVarsToDocument(source?: Element | ShadowRoot | null): void {
	if (!source) return;
	// 影子树内优先取一个真实元素（computed style 是解析后的继承值）
	const probe: Element | null = isShadowRoot(source)
		? ((source.querySelector('div') as Element | null) ?? (source as unknown as Element))
		: source;
	if (!probe || typeof getComputedStyle !== 'function') return;
	const computed = getComputedStyle(probe);
	const target = document.documentElement;
	THEME_VARS.forEach((name) => {
		const value = computed.getPropertyValue(name);
		if (value && value.trim()) target.style.setProperty(name, value.trim());
	});
}

/**
 * 把「应用可视区」的位置与尺寸写进 CSS 变量：--app-top/--app-left/--app-w/--app-h。
 *
 * 为什么需要：弹窗（Dialog）是 `position: fixed`，默认按**浏览器视口**居中。
 * 嵌在门户里时应用区在顶栏（z-index 999）下面，按视口居中会让弹窗顶部
 * 钻进顶栏底下 —— 标题被顶栏盖住，只剩描述行能看见。
 *
 * 改成按应用区（宿主盒子）居中后，弹窗就完整落在应用区域内。
 * 独立运行时没有宿主，直接用整个视口（默认值 0/0/100vw/100vh 也对）。
 */
export function syncViewportVars(): void {
	const host = getShadowHost();
	const target: HTMLElement = host ?? document.documentElement;
	if (!target) return;
	const rect = host
		? host.getBoundingClientRect()
		: ({ top: 0, left: 0, width: window.innerWidth, height: window.innerHeight } as DOMRect);
	target.style.setProperty('--app-top', `${Math.round(rect.top)}px`);
	target.style.setProperty('--app-left', `${Math.round(rect.left)}px`);
	target.style.setProperty('--app-w', `${Math.round(rect.width)}px`);
	target.style.setProperty('--app-h', `${Math.round(rect.height)}px`);
}

/**
 * 监听应用区变化：窗口缩放、门户内容区滚动、布局变化。
 * 返回取消监听的函数。
 */
export function watchViewportVars(): () => void {
	syncViewportVars();
	const onChange = () => syncViewportVars();
	window.addEventListener('resize', onChange);
	// 门户的内容区滚动时，宿主相对视口的位置会变（capture 才收得到内部滚动容器）
	window.addEventListener('scroll', onChange, { capture: true, passive: true });
	let ro: ResizeObserver | null = null;
	const host = getShadowHost();
	if (host && typeof ResizeObserver !== 'undefined') {
		ro = new ResizeObserver(onChange);
		ro.observe(host);
	}
	return () => {
		window.removeEventListener('resize', onChange);
		window.removeEventListener('scroll', onChange, { capture: true });
		ro?.disconnect();
	};
}
