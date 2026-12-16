import { createApp } from "vue";
import { qiankunWindow, renderWithQiankun } from "vite-plugin-qiankun/dist/helper";
import ElementPlus from "element-plus";
import "element-plus/dist/index.css";
import App from "./App.vue";
import { createRouter, createWebHistory } from "vue-router";
import "./styles.css";

/**
 * 统一侧边栏的路由表：加页面 = 加一条路由 + 加 PAGES 里的一项。
 * base 用 Vite 的 BASE_URL：生产是 /cmdb/，dev 是 /。
 */
// base = 门户挂载路径（/cmdb）。菜单在门户的菜单目录里定义，
// 这里的路由路径要和 sys_menu.menu_path 一一对应。
const router = createRouter({
  history: createWebHistory("/cmdb"),
  routes: [
    { path: "/", redirect: "/my" },
    { path: "/my", name: "my", component: App },
    { path: "/dept", name: "dept", component: App },
    { path: "/resource", name: "resource", component: App },
    { path: "/topo", name: "topo", component: App },
    { path: "/:pathMatch(.*)*", redirect: "/my" },
  ],
});

let app: ReturnType<typeof createApp> | null = null;

function render(props: Record<string, unknown> = {}) {
  app = createApp(App, { qiankunProps: props });
  app.use(ElementPlus);
  app.use(router);
  app.mount("#app");
}

if (qiankunWindow.__POWERED_BY_QIANKUN__) {
  renderWithQiankun({
    bootstrap() {
      return Promise.resolve();
    },
    mount(props) {
      render(props);
    },
    unmount() {
      app?.unmount();
      app = null;
    },
    update() {
      return Promise.resolve();
    },
  });
} else {
  render();
}
