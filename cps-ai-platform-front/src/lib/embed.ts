/**
 * 浮窗嵌入模式（widget / embed）
 *
 * 用途：把 AI 能力平台的对话页以「浮窗」的形式嵌进别的应用页面
 * （CMDB 智能查询、以后任何页面）。宿主页面用一行
 *   <script src="/ai-widget.js"></script>
 * 引入浮窗脚本，脚本内部用 iframe 打开本应用的对话页并带上 ?embed=1。
 *
 * 嵌入时：
 *   - 隐藏会话/Agent 侧栏（浮窗宽度有限，只留对话区）
 *   - 顶部给一个「关闭」按钮，通过 postMessage 通知宿主把浮窗收起
 *
 * 同源说明：浮窗脚本与本应用都跑在门户 nginx 下（同源），
 * 所以 iframe 里能直接读到宿主的 localStorage.userinfo（token），不用传参。
 */

/** 当前是不是嵌入（浮窗）模式 */
export const isEmbed = (() => {
	if (typeof window === 'undefined') return false;
	try {
		const params = new URLSearchParams(window.location.search);
		return params.get('embed') === '1' || params.get('embed') === 'true';
	} catch {
		return false;
	}
})();

/** 通知宿主：关闭浮窗 */
export function notifyHostClose() {
	if (typeof window === 'undefined') return;
	try {
		window.parent?.postMessage({ type: 'ai-widget:close' }, window.location.origin);
	} catch {
		/* 跨域时忽略 */
	}
}

/** 通知宿主：浮窗里的对话已经就绪 */
export function notifyHostReady() {
	if (typeof window === 'undefined') return;
	try {
		window.parent?.postMessage({ type: 'ai-widget:ready' }, window.location.origin);
	} catch {
		/* ignore */
	}
}
