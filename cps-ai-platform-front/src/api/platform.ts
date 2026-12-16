import { client } from './client';

/**
 * 平台自有的业务接口（不在 AgentScope 框架里，是我们加的）。
 *
 *  - /api/ai/*        能力治理（Skill / MCP / 插件 / 授权 / 能力包 / 飞书通道）
 *  - /api/ai-base/*   底座运行时（能力套餐、工具装配诊断）
 *
 * 跟框架的 REST（/agent /sessions /chat …）是**两套**：框架那套走
 * localStorage.server_url 指向的 AgentScope app，平台这套走同源。
 */
export const platformApi = {
	// ---- 能力治理 ----
	listGrant: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/grant');
		return res.data;
	},
	saveGrant: async (body: any) => {
		const res = await client.post('/api/ai/grant', body);
		return res.data;
	},
	deleteGrant: async (body: any) => {
		const res = await client.delete('/api/ai/grant', { data: body });
		return res.data;
	},

	listSkill: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/skill');
		return res.data;
	},
	listMcp: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/mcp');
		return res.data;
	},
	listPlugin: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/plugin');
		return res.data;
	},

	listFeishuChannel: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/feishu/channel');
		return res.data;
	},
	listFeishuGrant: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/feishu/grant');
		return res.data;
	},
	listFeishuIdentity: async () => {
		const res = await client.get<{ data: any[] }>('/api/ai/feishu/identity');
		return res.data;
	},

	// ---- 底座运行时 ----
	capabilities: async (account?: string) => {
		const res = await client.get<{ data: any }>('/api/ai-base/capabilities', {
			params: account ? { account } : undefined,
		});
		return res.data;
	},
	tools: async (account?: string) => {
		const res = await client.get<{ data: any }>('/api/ai-base/tools', {
			params: account ? { account } : undefined,
		});
		return res.data;
	},
	workspace: async () => {
		const res = await client.get<{ data: any }>('/api/ai-base/workspace');
		return res.data;
	},
	refreshWorkspace: async () => {
		const res = await client.post('/api/ai-base/workspace', {});
		return res.data;
	},

	// ---- 能力包（zip）----
	importPackage: async (kind: 'skill' | 'plugin', file: File) => {
		const form = new FormData();
		form.append('file', file);
		const res = await client.post(`/api/ai/${kind}/import`, form);
		return res.data;
	},
	exportPackage: async (kind: 'skill' | 'plugin', code: string) => {
		const res = await client.get(`/api/ai/${kind}/${encodeURIComponent(code)}/export`, {
			responseType: 'blob',
		});
		return res.data;
	},
};
