import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import qiankun from "vite-plugin-qiankun";

export default defineConfig(({ command }) => ({
  // 生产挂在 /cmdb/ 下（nginx 静态托管 + 宿主 qiankun 加载）
  base: command === "serve" ? "/" : "/cmdb/",
  plugins: [vue(), qiankun("cmdb", { useDevMode: true })],
  resolve: {
    alias: { "@": "/src" },
  },
  server: {
    host: true,
    port: 3013,
    cors: true,
    origin: "http://localhost:3013",
    proxy: {
      // CMDB 资源域（:9070）
      "/api/cmdb": {
        target: "http://127.0.0.1:9070",
        changeOrigin: true,
      },
      // AI 智能底座（:9073）：对话 / Agent / 会话
      "/api/ai-base": {
        target: "http://127.0.0.1:9073",
        changeOrigin: true,
      },
    },
  },
  build: {
    target: "modules",
    outDir: "dist",
    sourcemap: false,
    reportCompressedSize: false,
    chunkSizeWarningLimit: 1200,
    minify: "esbuild",
  },
}));
