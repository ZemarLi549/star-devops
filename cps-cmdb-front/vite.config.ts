import { defineConfig, type Plugin } from "vite";
import vue from "@vitejs/plugin-vue";
import qiankun from "vite-plugin-qiankun";

/**
 * 把构建产物 CSS 里的 `:root` 改写成 `:root, :host`。
 *
 * 为什么必须改：
 * 本应用作为 qiankun 子应用跑在门户里，门户开了 `strictStyleIsolation`，
 * 子应用的 CSS 活在 **Shadow DOM** 里。而 **`:root` 在影子树中不匹配任何元素**
 * （影子根不是元素）—— 于是 element-plus 定义在 `:root` 上的那 200 多个
 * `--el-*` 变量全部落空：
 *   - 下拉框没有边框、按钮变成纯文字、表格没有行线；
 *   - 抽屉/弹窗的遮罩、圆角、阴影全部丢失。
 *
 * 改成 `:root, :host` 后：独立运行时 `:root` 照旧生效；
 * 嵌在门户里由 `:host` 把同一批变量写到影子宿主上，再继承进影子树 ✓。
 *
 * 注意要在**压缩之后**改 —— esbuild 压缩会把 `:root` 写成 `:root{`，
 * 所以这个插件挂在 generateBundle 上，对最终产物做替换。
 */
function shadowDomRootVars(): Plugin {
  return {
    name: "cmdb-shadow-dom-root-vars",
    enforce: "post",
    apply: "build",
    // generateBundle 在**写盘之前**跑；writeBundle 已经写完了，改 source 不落盘
    generateBundle(_options, bundle) {
      for (const file of Object.values(bundle)) {
        if (file.type !== "asset" || !file.fileName.endsWith(".css")) continue;
        // asset 的 source 可能是 string，也可能是 Uint8Array
        const isBuffer = typeof file.source !== "string";
        const src = isBuffer ? Buffer.from(file.source as Uint8Array).toString("utf8") : (file.source as string);
        // 只改「选择器就是 :root」的规则，避开 :root:root / html:root 等其它写法
        const out = src.replace(/(^|[},;])(:root)(\s*[,{])/g, "$1$2,:host$3");
        if (out !== src) {
          file.source = isBuffer ? Buffer.from(out, "utf8") : out;
          this.warn?.(`已把 ${file.fileName} 的 :root 规则改写为 :root, :host（Shadow DOM 兼容）`);
        }
      }
    },
  };
}

export default defineConfig(({ command }) => ({
  // 生产挂在 /cmdb/ 下（nginx 静态托管 + 宿主 qiankun 加载）
  base: command === "serve" ? "/" : "/cmdb/",
  plugins: [vue(), qiankun("cmdb", { useDevMode: true }), shadowDomRootVars()],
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
