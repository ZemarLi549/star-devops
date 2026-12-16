/**
 * 平台侧的默认配置。
 *
 * 官方 WebUI 原本要让用户在「连接到服务器」页手填地址 + 用户名。
 * 我们把它二开成平台子应用后：
 *   - 地址默认**同源**（nginx 把 AgentScope app 的端点反代到 :8001），不用填
 *   - 用户名默认取平台登录账号
 * 这样打开就能用，不用再走一遍连接向导。
 */

export const PLATFORM_DEFAULTS = {
	/** 空串 = 同源（走 nginx 反代）；可用 VITE_DEFAULT_SERVER_URL 显式覆盖 */
	serverUrl: import.meta.env.VITE_DEFAULT_SERVER_URL ?? '',
	username: import.meta.env.VITE_DEFAULT_USERNAME ?? '',
	/**
	 * 平台形态下**永远**按「已配置」处理：地址默认同源，
	 * 直接进聊天页，不再显示官方 WebUI 的「连接到服务器」向导。
	 * 需要手动改地址时走 /setup 路由（SetupPage 还在）。
	 */
	configured: true,
};

/** 宿主主应用（cps-basic-app-front）的登录态 */
export interface PlatformSession {
	/** 平台访问令牌，调用 /api/ai/* 要带上 */
	token: string;
	/** 登录账号（AgentScope 的 X-User-ID、授权裁剪的主体都是它） */
	account: string;
	/** 当前工作区 */
	workspaceId: string;
}

/**
 * 宿主把登录态写在 localStorage.userinfo（cookie 工具的 type 是 localStorage），
 * 形如 {"value":{"token":"...","user_name":"admin","workspace_id":"..."}}。
 * 子应用自己不存凭据，只读。
 */
export function getSession(): PlatformSession {
	try {
		const raw = localStorage.getItem('userinfo');
		if (!raw) return { token: '', account: '', workspaceId: '' };
		const parsed = JSON.parse(raw);
		const envelope =
			parsed?.value && typeof parsed.value === 'object' ? parsed.value : parsed;
		return {
			token: envelope?.token ?? '',
			account: envelope?.user_name ?? '',
			workspaceId: envelope?.workspace_id ?? '',
		};
	} catch {
		return { token: '', account: '', workspaceId: '' };
	}
}

/** 首次进入时把默认值写进 localStorage（官方 WebUI 的读法） */
export function ensurePlatformDefaults(): void {
	if (!localStorage.getItem('server_url')) {
		localStorage.setItem('server_url', PLATFORM_DEFAULTS.serverUrl);
	}
	if (!localStorage.getItem('username')) {
		// 优先用宿主登录账号；直接打开子应用（没登录态）时退回 admin，
		// 否则 AgentScope app 会因为缺 X-User-ID 拒绝所有请求
		const session = getSession();
		localStorage.setItem('username', session.account || PLATFORM_DEFAULTS.username || 'admin');
	}
}
