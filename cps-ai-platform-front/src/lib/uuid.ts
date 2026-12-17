/**
 * 生成 UUID v4。
 *
 * ⚠️ 为什么不能直接用 `crypto.randomUUID()`：
 * 那个 API **只在安全上下文**（https 或 localhost/127.0.0.1）里有。
 * 平台平时是按局域网 IP 访问的（http://192.168.32.128/），
 * 那时 `window.isSecureContext === false`，`crypto.randomUUID` 是 undefined，
 * 一调用就抛 `TypeError: crypto.randomUUID is not a function`。
 *
 * 症状特别隐蔽：对话发送流程里正好有一处 randomUUID（在 try 之外），
 * 抛错后 Promise 直接 reject，**没有请求发出去、也没有报错提示**，
 * 表现为「按回车 / 点发送都没反应」。
 *
 * 这里统一走 uuid4()：有 randomUUID 就用，没有就用 getRandomValues 拼一个 v4
 * （getRandomValues 在任何上下文都有）。
 */
export function uuid4(): string {
	const c = globalThis.crypto as Crypto | undefined;
	if (c && typeof c.randomUUID === 'function') {
		return c.randomUUID();
	}
	const bytes = new Uint8Array(16);
	if (c && typeof c.getRandomValues === 'function') {
		c.getRandomValues(bytes);
	} else {
		for (let i = 0; i < bytes.length; i++) {
			bytes[i] = Math.floor(Math.random() * 256);
		}
	}
	// 版本 4 + 变体位
	bytes[6] = (bytes[6] & 0x0f) | 0x40;
	bytes[8] = (bytes[8] & 0x3f) | 0x80;
	const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
	return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export default uuid4;
