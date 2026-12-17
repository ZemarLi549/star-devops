# qiankun 子应用接入指南（star-devops）

> 本文是**照着做就能接上**的操作手册 + 踩坑清单。
> 样板：CMDB 智能查询（`cps-cmdb-front`，Vue）、AI 能力平台（`cps-ai-platform-front`，React）。
> 相关：`docs/生产部署-微前端Nginx配置部署.md`（nginx）、`docs/APISIX网关部署.md`（后端接口走网关）。

---

## 0. 三个角色，一句话对齐

| 角色 | 谁 | 干什么 |
|---|---|---|
| **门户**（主应用） | `cps-basic-app-front`（Vue3 + qiankun） | 登录、菜单、布局；把子应用挂进 `#sub_app` 容器 |
| **子应用** | 独立前端工程（Vue/React） | 只渲染自己的页面；菜单由门户定义；接口走网关 |
| **配置面** | `sys_menu`（菜单表）+ `sys_deploy_meta_info`（微应用入口表） | 决定「菜单在哪」「子应用从哪加载」 |

> 子应用**没有**登录页、**不注册**自己的菜单、**不直接**被浏览器访问路径决定形态。

---

## 1. 接入七步

### ① 菜单表 `sys_menu`

```sql
-- 顶层：分组（isgroup=true, ismenu=false）—— 否则门户侧边栏只会显示它自己
INSERT INTO sys_menu (menu_name, parent_id, module_type, menu_path, isgroup, ismenu, sort_num)
VALUES ('CMDB 智能查询', 0, 'CMDB_QUERY', '/cmdb', true, false, 5);

-- 子项：真正的菜单（ismenu=true）
INSERT INTO sys_menu (menu_name, parent_id, module_type, menu_path, isgroup, ismenu, sort_num)
VALUES ('资源查询', <上一步的 menu_id>, 'CMDB_QUERY', '/cmdb/resource', false, true, 2);
```

要点：

| 字段 | 规则 |
|---|---|
| `module_type` | **每个子应用一个值**（`CMDB_QUERY` / `AI_CAPABILITY`），门户靠它把菜单和子应用对上；两个子应用不能共用 |
| `menu_path` | 子应用的**浏览器路径**，要等于 qiankun 的 `activeRule` 前缀 |
| `isgroup` / `ismenu` | 顶层分组：`isgroup=true, ismenu=false`；子项：`ismenu=true` |
| `sort_num` | 门户按 **sort_num DESC** 排序（相同值按创建时间）→ **别给两个菜单同一个 sort_num**，否则顺序会乱 |

### ② 微应用入口表 `sys_deploy_meta_info`

```sql
UPDATE sys_deploy_meta_info
   SET module_url = 'http://192.168.32.128:80/cmdb/index.html'
 WHERE module_name = 'cmdb';
```

- `module_url` 存的是 **base64**（后端返回时也是 base64，门户侧 `atob` 解）→ 用 SQL 直接改要自己 base64：
  `UPDATE ... SET module_url = encode(convert_to('http://...','UTF8'),'base64')`。
- **必须指向入口 HTML**（`/cmdb/index.html`），不能是目录（`/cmdb/`）—— 见 §4.1。

### ③ nginx：同前缀路径拆三类

```nginx
# ① 静态资源（构建时 base=/cmdb/，资源路径是绝对的）
location ~ ^/cmdb/(assets/.*)$ {
    alias /data/apps/star-devops/cps-cmdb-front/dist/$1;
    access_log off;
    expires 7d;
}

# ② qiankun 加载子应用的入口 HTML
location = /cmdb/index.html {
    alias /data/apps/star-devops/cps-cmdb-front/dist/index.html;
}

# ③ 其余同前缀路径 -> 门户 SPA（门户再把子应用挂上去）
location /cmdb/ {
    try_files $uri /index.html;
}
```

> ⚠️ alias 里的正则捕获要带 `.*`（`^/cmdb/(assets/.*)$`），
> 只写 `(assets)` 会让 nginx 认为目标是目录 → **301** 补斜杠 → 资源加载失败。

### ④ 门户侧：菜单 → 子应用的映射

`cps-basic-app-front/src/globals/constant.ts`：

```ts
export const MODULE_ID = {
  CMDB_QUERY: 'CMDB_QUERY',
  AI_CAPABILITY: 'AI_CAPABILITY',
};
```

`cps-basic-app-front/src/menu/index.ts`：把**菜单路径前缀**映射到 module_type：

```ts
export const menuTitleMap = {
  cmdb: MODULE_ID.CMDB_QUERY,
  'ai-platform': MODULE_ID.AI_CAPABILITY,
};
```

### ⑤ 门户侧：路由与容器

`cps-basic-app-front/src/router/index.tsx`（子应用路径由 `Container.vue` 承载）：

```tsx
{ path: '/cmdb/:pathMatch(.*)*', name: 'cmdb-micro-app',
  component: () => import('@/views/Container.vue') },
```

`cps-basic-app-front/src/layout/components/AppMain.vue`：**真正的 qiankun 容器**

```html
<div class="base-application-content">
  <router-view v-slot="{ Component }"> ... </router-view>
  <div v-show="showChild" id="sub_app" style="height: 100%"></div>
</div>
```

> ⚠️ **`id="sub_app"` 只能有一个**！qiankun 用 `document.querySelector('#sub_app')` 找容器，
> 重复 id 会让它挂到**看不见的那个**上（页面白屏/位置错乱）。
> `views/Container.vue` 里不要再放第二个 `#sub_app`。

### ⑥ 子应用侧：挂载点与 basename

| 要求 | 说明 |
|---|---|
| 路由 basename | `createBrowserRouter(routes, { basename: BASE_NAME })`，`BASE_NAME` 用 `import.meta.env.BASE_URL`（vite `base` 决定） |
| vite `base` | 生产必须带前缀：`base: '/cmdb/'`；dev 时 `'/'` |
| 嵌入标志 | `import { qiankunWindow } from 'vite-plugin-qiankun/dist/helper'` → `qiankunWindow.__POWERED_BY_QIANKUN__`（**标志在 window.proxy 上**，直接读 `window.__POWERED_BY_QIANKUN__` 是 undefined） |
| 高度 | 嵌入时根容器用 `h-full`（填满 qiankun 容器），独立跑才用 `h-screen` |

### ⑦ 接口与登录

- 子应用从 `localStorage.userinfo`（信封 `{value:{token,...}}`）取门户签发的 token；
- 请求头带 **`Token`**（不是 `Authorization: Bearer`）；
- 收到 401 → 清 `localStorage.userinfo` + 跳 `/login`（门户接管）；
- 接口路径走网关前缀（`/api/cmdb/*`、`/api/ai-base/*`…），nginx 转到 APISIX。

---

## 2. 门户 qiankun 注册长什么样

`cps-basic-app-front/src/plugin/qiankun/micro-app.ts`：

```ts
const microApps = microAppsData.map(item => ({
  name: item.name,                 // 与 sys_menu.module_type 对应
  entry: item.entry,               // 同源化后的入口地址
  activeRule: item.activeRule,     // ['/cmdb', '/cmdb-resource-ops'] 前缀匹配
  container: '#sub_app',
  sandbox: { strictStyleIsolation: true },
  props: { action, hasPathAuth, isMicroProjectDeploy },
}));
registerMicroApps(microApps, { beforeLoad, beforeMount, afterMount });
```

**入口同源化**（`toSameOriginPath`）：Admin 下发的是绝对地址（`http://192.168.32.128:80/cmdb/index.html`），
但页面可能从 `127.0.0.1` / 反代域名打开 → 绝对地址会变成跨域 fetch → 被 CORS 拦掉 → 子应用只剩空壳。
所以**只取 path**，让所有微应用都由同一个 nginx 提供（同源加载）。

---

## 3. 踩过的坑（按报错/现象查）

### 3.1 同一页面「有时独立、有时嵌入」

**现象**：从门户菜单点进去是嵌入态（带门户框架）；刷新/粘贴地址变成子应用独立运行（自带图标栏）。

**原因**：nginx 用 `location /xxx/ { alias ...dist/; }` 把整个前缀吃掉了 —— 而 `/xxx/yyy` 本来是**门户的路由**。

**解决**：§1③ 拆三类（资源 / 入口 HTML / 其余→门户）。

### 3.2 嵌入后**完全没样式**（Tailwind 失效）

**现象**：子应用内容渲染出来了，但全是纯文本、按钮没样式、布局塌了。

**原因**：**React 的 `createRoot(container).render()` 会清空容器里的内容**。
qiankun 把子应用的 CSS（Tailwind）放在同一个容器里的 `<qiankunhead>` 中
（import-html-entry 会把 `<link rel=stylesheet>` 内联成 `<style>` 放进去），
React 一渲染就把 `<qiankunhead>` 连同 CSS 一起删了。

**解决**：子应用渲染到**自己的 `#root`**，不要用 qiankun 传进来的 container：

```tsx
function resolveContainer(props) {
  const own = document.getElementById('root');      // ← 优先用自己的
  if (own) return own;
  return props['container'] as HTMLElement;           // 兜底
}
```

> 排查手法：浏览器控制台看 `document.querySelectorAll('style').length`
> 和 `getComputedStyle(el).display`（Tailwind 的 `flex` 变成 `block` 就是样式没进来）。

### 3.3 子应用挂到了看不见的地方

**现象**：路由对、URL 对，但页面空白。

**原因**：页面里有**两个 `id="sub_app"`**（AppMain 一个、Container.vue 一个），
qiankun 的 `querySelector('#sub_app')` 命中了第一个（可能 `v-show=false`）。

**解决**：`id="sub_app"` 全局只留一个。

### 3.4 嵌入后内容被裁掉一半 / 页面能滚

**原因**：子应用根容器用 `h-screen`（100vh），而门户给的内容区是 `calc(100vh - 57px)` → 溢出。

**解决**：嵌入时用 `h-full`；侧栏里的 `min-h-svh` 也改成 `min-h-0`。

### 3.5 `window.__POWERED_BY_QIANKUN__` 是 undefined

**原因**：qiankun 沙箱里标志在 `window.proxy` 上。

**解决**：`import { qiankunWindow } from 'vite-plugin-qiankun/dist/helper'`。

### 3.6 子应用只剩空壳 / 报 CORS

**原因**：入口地址是绝对地址，页面域名不同 → 跨域。

**解决**：门户侧同源化（`toSameOriginPath`）；或让 Admin 里的 module_url 用相对路径。

### 3.7 菜单顺序乱

**原因**：门户按 `sort_num DESC` 排序，同值按创建时间。

**解决**：每个菜单给**唯一**的 sort_num。

### 3.8 侧边栏只显示分组、不显示子项

**原因**：顶层菜单 `ismenu=true` → 渲染成叶子节点，没有子菜单可展开。

**解决**：顶层用 `isgroup=true, ismenu=false`，子项 `ismenu=true`。

### 3.9 资源 301 / 加载失败

**原因**：nginx alias 的正则捕获写成目录（`(assets)` 而不是 `(assets/.*)`）→ nginx 补斜杠。

**解决**：alias 用 `^/xxx/(assets/.*)$` + `dist/$1`。

### 3.10 嵌入门户后**子应用样式泄漏**，把门户布局冲塌

**现象**：门户的顶栏/菜单位置错乱、整页被顶上去（`main-container` 的 top 变成负数）。

**原因**：qiankun 2.10 **忽略每个子应用自己的 `sandbox` 配置**，只认全局 `start()` 的配置
→ 沙箱没开 → 子应用的 Tailwind 全局样式（preflight 等）直接作用在门户上。

**解决**：沙箱统一在 `start()` 里配（`AppMain.vue` / `Container.vue` 都调 start）：

```ts
start({
  prefetch: false,
  sandbox: { strictStyleIsolation: true },   // 用 Shadow DOM 隔离样式
});
```

开了 Shadow DOM 后要注意：**子应用自己的 `:root` 变量在 shadow root 里不生效**
（`:root` 匹配不到 shadow 内的任何元素）→ 依赖变量的类会走默认值。
需要的话在子应用 CSS 里补一份 `:host` 选择器。

### 3.11 子应用内容比容器高，把门户一起带着滚

**现象**：子应用内容被裁掉一半，门户的滚动位置莫名其妙。

**原因**：高度链断了一环（中间某个 wrapper 是「内容高度」auto），
内容比容器高 → 溢出 → 浏览器滚动时把**祖先**（门户的滚动容器）也滚了。

**解决**：给每一层「高度不确定」的 wrapper 一个确定高度（`height: 100%`），
并把空的挂载点收掉（`#root:empty { display: none }`）。

### 3.12 React 子应用：CSS 会被 React 一起删掉

**现象**：页面内容在，但**完全没样式**（Tailwind 全失效）。

**原因**：qiankun 把子应用的 CSS（`<link>` 被 import-html-entry 内联成 `<style>`）
放在容器里的 `<qiankunhead>` 中；而 **React 的 `createRoot(container).render()` 会清空容器内容**
→ `<qiankunhead>` 连同 CSS 一起被删。

**解决**：React 子应用渲染到**自己的 `#root`**，不要用 qiankun 传进来的 container：

```tsx
function resolveContainer(props) {
  const own = document.getElementById('root');
  if (own) return own;
  return props['container'] as HTMLElement;
}
```

### 3.13 **局域网 IP 访问时 `crypto.randomUUID` 不存在** → 发送按钮点了没反应

**现象**：用 `http://192.168.32.128/`（局域网 IP）打开子应用，页面正常、能加载数据，
但**点发送 / 按回车都没反应**，控制台也没有报错。

**原因**：`crypto.randomUUID()` 是**安全上下文**才有的 API（https 或 localhost）。
局域网 IP 是非安全上下文（`window.isSecureContext === false`），
`crypto.randomUUID` 是 `undefined` → 一调用就抛 `TypeError`。
对话的发送流程里正好有一处 randomUUID，而且**在 try 之外** → Promise 直接 reject，
请求根本没发出去，错误又被上层 catch 吞掉 → 完全没有提示。

> 用 `http://127.0.0.1/` 测是好的（localhost 是安全上下文），所以很容易漏掉。

**解决**：统一走自己的 `uuid4()`（有 randomUUID 就用，没有就用 `getRandomValues` 拼）：

```ts
// src/lib/uuid.ts
export function uuid4(): string {
    const c = globalThis.crypto as Crypto | undefined;
    if (c && typeof c.randomUUID === 'function') return c.randomUUID();
    const bytes = new Uint8Array(16);
    if (c?.getRandomValues) c.getRandomValues(bytes);
    else for (let i = 0; i < 16; i++) bytes[i] = Math.floor(Math.random() * 256);
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
```

**排查手法**：浏览器控制台 `window.isSecureContext` + `typeof crypto.randomUUID`，
两个 origin 各测一次（127.0.0.1 vs 局域网 IP），差异一眼可见。

### 3.14 子应用的深色主题和门户割裂

门户是浅色的，子应用如果跟着系统 `prefers-color-scheme` 变深色，嵌进去就很跳。
子应用默认**浅色**（跟随门户），用户手动切主题才记到 localStorage。

### 3.15 子应用里的「浮窗」类功能要挂在门户上

浮窗（右下角的 AI 助手）如果写在**子应用的 index.html** 里：
qiankun 沙箱里执行入口 HTML 的外部 script 不可靠（元素会被挂到 shadow root 里，位置还不对）。
所以这类「跨应用」的小组件统一由**门户**加载（`<script src="/ai-widget.js">`），全平台每个页面都生效。

### 3.16 嵌入后**分割线看不见 / 下拉框透明 / 背景色丢失**

**现象**：子应用**独立访问完全正常**，一嵌进门户就：
分割线消失、下拉框/弹窗背景透明、面板没有底色。

**原因**（两条，都是 Shadow DOM 的规定，不是 bug）：

1. **`:root` 在影子树里不匹配任何元素** → 写在 `:root {}` 里的
   `--border` / `--card` / `--popover` / `--canvas` 全是 undefined
   → `bg-popover` 计算值失效 → transparent；`border-border` 同理 → 描边消失。
   修法：`:root, :host { … }`。
2. **`@property` 在影子树里被忽略**（注册表是 document 级的）→ Tailwind v4 的
   `--tw-border-style` 取不到值 → `.border{border-style:var(--tw-border-style)}`
   计算值失效 → `border-style:none` → **全站所有 `border`/`divide-*` 静默消失**，
   `box-shadow`/`transform`/`ring` 同样失效。
   修法：在 `:root, :host` 里手动补上 Tailwind 的兜底默认值。

另外 Radix 的浮层默认 portal 到 `document.body`，出了影子树拿不到变量 → 透明，
要把 `container` 指回影子根（用 `getRootNode()` 找，不能直接传元素）。

> 完整排查步骤、自查脚本和代码位置见 **[ShadowDOM样式踩坑.md](ShadowDOM样式踩坑.md)**。

---

## 4. 自检清单

```bash
# ① 路径归门户
curl -s http://127.0.0.1/cmdb/resource | head -c 80      # 应是门户 HTML（标题=鑫图平台）
# ② 入口 HTML 是子应用的
curl -s http://127.0.0.1/cmdb/index.html | head -c 80     # 应是子应用 HTML
# ③ 资源能加载（不能 301）
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1/cmdb/assets/index-xxx.js
# ④ 接口带 token 通
TOKEN=$(curl -s -X POST http://127.0.0.1/auth/login -H 'Content-Type: application/json' \
  -d '{"account":"admin","password":"star@1q2w"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['tokenInfo']['token'])")
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1/api/cmdb/ci-types -H "Token: $TOKEN"
```

浏览器侧：

- 菜单能点进子应用 → URL 变了、页面在门户框架内（顶部有门户导航）；
- **F5 刷新后形态不变**（这是 3.1 的关键验收点）；
- 页面**有样式**（Tailwind 类生效：圆角、间距、按钮）；
- 内容区不溢出（底部不被裁）；
- 子应用左侧导航在（对话/技能/MCP/…），门户导航也在。

---

## 5. 本地开发时的入口

门户 dev 模式（`VITE_NAME=development`）**不读 Admin 的 module_url**，而是写死 localhost：

| 微应用 | dev 地址 |
|---|---|
| AI 人效 | http://localhost:3011/ |
| CMDB | http://localhost:3013/ |
| AI 能力平台 | http://localhost:3015/ |

（见 `micro-app.ts` 的 `name === 'development'` 分支。）

所以本地调子应用要**先起子应用的 dev server**，否则门户里点菜单是空壳。

---

## 6. 归档：本次接入实际改了什么

| 位置 | 改动 |
|---|---|
| `sys_menu` | 新增分组 + 子菜单（module_type 区分两个子应用） |
| `sys_deploy_meta_info` | module_url 指向 `/xxx/index.html`（base64） |
| nginx | 同前缀路径拆三类（资源 / 入口 / 其余→门户） |
| 门户 `constants.ts` / `menu/index.ts` | MODULE_ID + menuTitleMap |
| 门户 `router/index.tsx` | `/cmdb/:pathMatch(.*)*`、`/ai-platform/:pathMatch(.*)*` → Container.vue |
| 门户 `AppMain.vue` / `Container.vue` | 唯一的 `#sub_app` 容器 |
| 子应用 `main.tsx` / `AppLayout.tsx` | 挂载到自己的 `#root`；嵌入时 `h-full` |
