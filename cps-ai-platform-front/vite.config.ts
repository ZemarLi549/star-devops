import { createRequire } from 'node:module';
import path from 'path';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, normalizePath } from 'vite';
import { viteStaticCopy } from 'vite-plugin-static-copy';
import svgr from 'vite-plugin-svgr';
import qiankun from 'vite-plugin-qiankun';

const require = createRequire(import.meta.url);
const vadRoot = path.dirname(require.resolve('@ricky0123/vad-web'));
const ortRoot = path.dirname(
	createRequire(require.resolve('@ricky0123/vad-web')).resolve('onnxruntime-web'),
);

export default defineConfig(({ command }) => ({
	// 生产挂在 /ai-platform/ 下（宿主 qiankun 加载）
	base: command === 'serve' ? '/' : '/ai-platform/',
	plugins: [
		react(),
		qiankun('ai-platform', { useDevMode: true }),
		tailwindcss(),
		svgr(),
		viteStaticCopy({
			targets: [
				{
					src: normalizePath(path.join(vadRoot, 'vad.worklet.bundle.min.js')),
					dest: 'voice',
					rename: { stripBase: true },
				},
				{
					src: normalizePath(path.join(vadRoot, 'silero_vad_v5.onnx')),
					dest: 'voice',
					rename: { stripBase: true },
				},
				{
					src: normalizePath(path.join(ortRoot, 'ort-wasm-simd-threaded.{mjs,wasm}')),
					dest: 'voice',
					rename: { stripBase: true },
				},
			],
		}),
	],
	server: {
		port: 3015,
		host: true,
		proxy: {
			// 平台自有接口（能力治理 / 底座运行时）
			'/api/ai': 'http://127.0.0.1:9073',
			'/api/ai-base': 'http://127.0.0.1:9073',
			// 框架 REST（Agent / 会话 / 聊天 …）
			'/agent': 'http://127.0.0.1:8001',
			'/sessions': 'http://127.0.0.1:8001',
			'/chat': 'http://127.0.0.1:8001',
			'/credential': 'http://127.0.0.1:8001',
			'/mcp': 'http://127.0.0.1:8001',
			'/skill': 'http://127.0.0.1:8001',
			'/knowledge_bases': 'http://127.0.0.1:8001',
			'/schedule': 'http://127.0.0.1:8001',
			'/channels': 'http://127.0.0.1:8001',
			'/workspace': 'http://127.0.0.1:8001',
			'/hub': 'http://127.0.0.1:8001',
		},
	},
	resolve: {
		alias: {
			'@': path.resolve(__dirname, './src'),
			'next/navigation': path.resolve(__dirname, './src/lib/next-navigation-shim.ts'),
		},
	},
	optimizeDeps: {
		include: ['mime-types'],
	},
}));
