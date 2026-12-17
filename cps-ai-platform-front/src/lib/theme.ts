/**
 * 主题（浅色 / 深色）的读取与落地。
 *
 * 为什么要单独一个模块：
 * 1. index.html 里的主题脚本在 **<head>**，qiankun 只执行 <body> 里的脚本，
 *    嵌在门户里时它**根本没跑过** → 深色类从来没加过；
 * 2. 影子树里 **:root / .dark 都匹配不到**（documentElement 在影子树之外），
 *    深色令牌必须落在**应用根节点**上；
 * 3. 子应用**不能**去改 documentElement 的 dark —— 那是门户自己的主题开关，
 *    改了会把整个门户一起切黑。
 */
export const THEME_KEY = 'ai_platform_theme';

/** 当前是否深色：本地选择优先，否则跟着门户（documentElement.dark） */
export function resolveDark(): boolean {
	try {
		const saved = localStorage.getItem(THEME_KEY);
		if (saved) return saved === 'dark';
	} catch {
		/* localStorage 不可用时忽略 */
	}
	return (
		typeof document !== 'undefined' &&
		document.documentElement.classList.contains('dark')
	);
}

/** 把 dark 类加到给定节点上（阴影树内的应用根节点等） */
export function applyDarkClass(dark: boolean, targets: Array<Element | null | undefined>): void {
	targets.forEach((t) => {
		if (t && t.classList) t.classList.toggle('dark', dark);
	});
}

/**
 * 监听主题变化：门户自己切了主题、或同源另一个标签页改了 localStorage。
 * 返回取消监听的函数。
 */
export function watchTheme(onChange: (dark: boolean) => void): () => void {
	const onClassChange = () => onChange(resolveDark());

	let mo: MutationObserver | null = null;
	if (typeof MutationObserver !== 'undefined' && document.documentElement) {
		mo = new MutationObserver(onClassChange);
		mo.observe(document.documentElement, {
			attributes: true,
			attributeFilter: ['class'],
		});
	}

	const onStorage = (e: StorageEvent) => {
		if (e.key === THEME_KEY || e.key === null) onChange(resolveDark());
	};
	window.addEventListener('storage', onStorage);

	return () => {
		mo?.disconnect();
		window.removeEventListener('storage', onStorage);
	};
}
