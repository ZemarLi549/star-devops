import { createApp } from "vue";
import { qiankunWindow, renderWithQiankun } from "vite-plugin-qiankun/dist/helper";
import ElementPlus, { ElSelect } from "element-plus";
import "element-plus/dist/index.css";
import App from "./App.vue";
import { createRouter, createWebHistory } from "vue-router";
import "./styles.css";
import { setTeleportTarget, teleportTarget } from "./teleport";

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
  ],
});

/**
 * 本子应用自己的路径。
 *
 * 门户的路径（/ai-platform/*、/usermanage/* …）**不属于**这里。
 * vue-router 的 history 监听的是 window 的 popstate，而门户的路由也在监听同一个事件
 * —— 浏览器后退/前进时两个路由都会处理。
 *
 * vue-router 对**任何** popstate 都会接管并把 base 拼回 URL（/cmdb/ai-platform/chat），
 * 门户的路由随即就匹配不上了 → 用户被卡在子应用里，出不去。
 *
 * 所以：不在自己路径范围内的导航一律**中止**（return false），
 * 让门户自己处理，URL 原样不动。
 */
const OWN_PATHS = new Set(["/", "/my", "/dept", "/resource", "/topo"]);
router.beforeEach((to) => {
  if (!OWN_PATHS.has(to.path)) {
    return false;
  }
  return true;
});

let app: ReturnType<typeof createApp> | null = null;

/**
 * 挂载点：必须在 qiankun 给的容器里找自己的 #app。
 *
 * 为什么不能直接 app.mount("#app")：
 *   - qiankun 开了 strictStyleIsolation（Shadow DOM）后，#app 在 shadow root 里，
 *     而 `document.querySelector("#app")` **穿不进 shadow root** → Vue 挂载失败，
 *     页面一片空白（控制台只有一句 "mount target selector returned null"）。
 *   - 也不能挂到 shadow root 本身：那会把 qiankun 放在容器里的 <qiankunhead>
 *     （子应用的 CSS 就在里面）一起清掉 → 又是没样式。
 * 所以：在容器（Element | ShadowRoot）内部查 #app，查不到再退回 document。
 */
function resolveContainer(props: Record<string, unknown>): Element | ShadowRoot {
  const given = props["container"] as (Element | ShadowRoot) | undefined;
  const own = given?.querySelector?.("#app") ?? document.querySelector("#app");
  if (own) return own;
  if (given) return given;
  throw new Error("找不到挂载点：#app 与 qiankun container 都没有");
}

/**
 * 让 element-plus 的浮层挂回**影子树内**。
 *
 * element-plus 的下拉/弹层默认 teleport 到 document.body，跑出影子树就
 * 既没有样式（组件 CSS 在影子树的样式表里）也没有 --el-* 变量
 * → 下拉框透明、没边框。
 *
 * 改的是 ElSelect.props.appendTo 的默认值 —— 这个 prop 对象是
 * el-select / el-tooltip / el-dropdown / el-popover **共用**的，
 * 所以改一次，所有浮层（包括分页器内部那个「每页条数」下拉）都跟着走。
 */
function patchFloatingLayerTarget(): void {
  const props = ElSelect.props as any;
  if (!props.appendTo) return;
  props.appendTo.default = () => teleportTarget.value;
}

function render(props: Record<string, unknown> = {}) {
  app = createApp(App, { qiankunProps: props });
  app.use(ElementPlus);
  app.use(router);
  const mountPoint = resolveContainer(props);
  // 浮层锚点：应用自己的根节点（在影子树内，且不在滚动容器里）
  setTeleportTarget(mountPoint instanceof HTMLElement ? mountPoint : undefined);
  patchFloatingLayerTarget();
  app.mount(mountPoint);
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
