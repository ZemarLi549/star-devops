# Shadow DOM 样式踩坑（qiankun + Tailwind v4）

> 适用范围：`cps-ai-platform-front`（React + Tailwind v4）以 qiankun 子应用方式
> 嵌入门户 `cps-basic-app-front` 时。门户开了 `strictStyleIsolation`，
> 子应用的 CSS 全部活在 **Shadow DOM** 里。
>
> 症状统一表现为：**分割线看不见、下拉框/弹窗透明、背景色丢失**，
> 但独立访问 `/ai-platform/index.html` 完全正常 —— 因为独立运行时没有影子树。

---

## 一、五条必须记住的规则

Shadow DOM 是一条**样式隔离边界**，以下四条规则在影子树里和普通文档里行为不同：

| # | 规则 | 影子树里的表现 | 正确写法 |
|---|------|----------------|----------|
| 1 | `:root` | **不匹配任何元素**（影子根不是元素） | `:root, :host` |
| 2 | `@property` | **被忽略**（注册表是 document 级的） | 手动补 `initial-value` |
| 3 | 继承链 | 变量**从宿主继承进来**，影子树内 `:root` 不会重新定义 | 关键令牌写 `:host` |
| 4 | `document.getElementById` | **不穿透影子树**，返回 `null` | 用 `getRootNode()` 找 ShadowRoot |

### 1. `:root` 在影子树里不匹配任何元素

```css
/* ❌ 子应用独立跑正常，嵌进门户后变量全是 undefined */
:root {
  --border: #dde2ea;
  --popover: #fff;
}

/* ✅ 两种模式都生效 */
:root,
:host {
  --border: #dde2ea;
  --popover: #fff;
}
```

变量 undefined 时的连锁反应：

```
bg-popover      → background-color: var(--popover) → 计算值失效 → transparent  ⇒ 下拉框透明
border-border   → border-color: var(--border)    → 计算值失效 → 描边消失
bg-canvas       → 同上                          ⇒ 面板没有底色
```

> `:host` 只在影子树里有意义，独立运行时不会匹配任何东西 —— 两条并写最省心。

### 2. `@property` 在影子树里无效（**Tailwind v4 的重灾区**）

Tailwind v4 把工具类的默认值放在 `@property` 注册里：

```css
@property --tw-border-style { syntax: "*"; inherits: false; initial-value: solid; }
.border { border-style: var(--tw-border-style); border-width: 1px; }
```

影子树里的 `@property` **不生效** → `--tw-border-style` 取不到值 →
`border-style` 计算值失效 → `none` → **全站所有 `border` / `border-t` / `divide-x` 静默消失**。
同理失效的还有 `box-shadow` / `transform` / `ring` / `gradient`。

实测：

```
影子树内   --tw-border-style = ""          → border-width=0px style=none
独立运行   --tw-border-style = "solid"     → border-width=1px style=solid
```

Tailwind 自己也准备了兜底（在 `@supports` 里），但那段只在**浏览器不支持 `@property`** 时才生效；
现代浏览器支持 `@property` → 兜底不启用，而影子树里又注册不上 → **两边落空**。

**修法**：在 `index.css` 里手动补上 Tailwind 的兜底值（等价于各 `@property` 的 `initial-value`）：

```css
:root,
:host {
  --tw-border-style: solid;
  --tw-translate-x: 0;  --tw-translate-y: 0;  --tw-translate-z: 0;
  --tw-rotate-x: initial;  --tw-rotate-y: initial;  --tw-rotate-z: initial;
  --tw-scale-x: 1;  --tw-scale-y: 1;  --tw-scale-z: 1;
  --tw-shadow: 0 0 #0000;  --tw-shadow-color: initial;
  --tw-ring-shadow: 0 0 #0000;  --tw-ring-offset-shadow: 0 0 #0000;
  --tw-inset-shadow: 0 0 #0000;  --tw-inset-ring-shadow: 0 0 #0000;
  /* …其余同理，见源码 index.css */
}
```

> 这段是**一次性**的：升级 Tailwind 大版本后要重新对照新的 `@property` 清单补。

### 3. 深色类要落在**应用根节点**上

`index.html` 里的主题脚本在 `<head>`，而 **qiankun 只执行 `<body>` 里的脚本** ——
嵌进门户时它根本没跑过，`dark` 类从来没加过。

而且即使加上了，加在 `documentElement` 上也没用：它在影子树**外面**，影子树里的 `.dark {}` 匹配不到。

```ts
// 应用根节点（影子树内）+ 影子宿主
applyDarkClass(dark, [container, host]);
```

**不要**去改 `documentElement` 的 `dark` —— 那是门户自己的主题开关，改了会把整个门户一起切黑。

### 4. 浮层（Radix Portal）必须挂回影子树

Radix 的 `Select / DropdownMenu / Popover / Tooltip / Dialog` 默认 portal 到 `document.body`，
出了影子树就拿不到变量 → 透明。

```ts
// ❌ 传普通元素 → 浮层全跑到 document.body
setPortalContainer(container);

// ✅ 用 getRootNode() 往上找到 ShadowRoot
const root = node.getRootNode();          // ← 关键
container = root instanceof ShadowRoot ? root : node;
```

Radix 的 `<Portal container={...}>` 接受 `DocumentFragment`，ShadowRoot 正是 DocumentFragment ✓。

### 5. 弹窗要按**应用区**定位，不是按浏览器视口

门户顶栏是 `position: fixed; z-index: 999`，而 Radix Dialog 是 `z-50` 的 `position: fixed`。
按视口居中时，弹窗会**顶部钻进顶栏底下 —— 标题被盖住**，只剩描述行能看见。

修法：运行时把「应用区（宿主盒子）」的位置与尺寸写进 CSS 变量，弹窗按它居中：

```ts
// lib/portal-container.ts
export function syncViewportVars(): void {
  const host = getShadowHost();
  const target = host ?? document.documentElement;
  const rect = host ? host.getBoundingClientRect()
                    : { top: 0, left: 0, width: innerWidth, height: innerHeight };
  target.style.setProperty('--app-top', `${rect.top}px`);
  target.style.setProperty('--app-left', `${rect.left}px`);
  target.style.setProperty('--app-w', `${rect.width}px`);
  target.style.setProperty('--app-h', `${rect.height}px`);
}
```

```tsx
// components/ui/dialog.tsx
'fixed top-[calc(var(--app-top)+var(--app-h)/2)] left-[calc(var(--app-left)+var(--app-w)/2)] …'
'fixed top-[var(--app-top)] left-[var(--app-left)] h-[var(--app-h)] w-[var(--app-w)] …'   // 遮罩
```

配套的两处改动（否则弹窗放不下）：

- `DialogContent` 改成 **flex 列**（`flex flex-col overflow-hidden`）+ `max-h-[calc(var(--app-h)-2rem)]`；
  `DialogHeader` / `DialogFooter` 加 `shrink-0`；
- 弹窗里的滚动区从 `max-h-[75vh] overflow-y-auto` 改成 `min-h-0 flex-1 overflow-y-auto`
  （`75vh` 是视口高度，应用区比视口矮，按视口算就会超出）。

> 独立运行时没有宿主 → 变量回落到 `0/0/100vw/100vh` → 行为和以前一致。

### 6. element-plus 组件库：`:root` 变量 + 浮层 teleport（**CMDB 智能查询**）

门户用的 element-plus 是**定制版**（SCSS 变量改名成 `--basic-el-*`），
CMDB 智能查询用的是**原版**（`--el-*`）—— 两边变量名前缀不同，互不干扰。

原版 element-plus 有两个坑：

**① 200 多个 `--el-*` 变量定义在 `:root` 上** → 影子树里全部落空 →
下拉框没边框、按钮变纯文字、表格没行线、抽屉没圆角阴影。

修法（**构建产物层面**改，CMDB 用了 vite 插件 `shadowDomRootVars()`）：
把压缩后 CSS 里的 `:root{` 改写成 `:root,:host{` —— 独立运行仍走 `:root`，
嵌入门户由 `:host` 把变量写到影子宿主上再继承进去。

> 注意挂在 `generateBundle`（写盘前）；挂 `writeBundle` 改了也不落盘。
> 另外 esbuild 压缩后是 `:root{`，正则要按压缩后的形态写。

**② 浮层默认 teleport 到 `document.body`** → 跑出影子树，
既没有组件 CSS（样式表在影子树里）也没有 `--el-*` 变量 → **下拉框透明**。

修法：把 element-plus 的 `appendTo` 默认值改成「应用根节点」（在影子树内）：

```ts
// ElSelect / ElTooltip / ElDropdown / ElPopover 共用同一个 props 对象，改一次全生效
import { ElSelect } from "element-plus";
(ElSelect.props as any).appendTo.default = () => teleportTarget.value;
```

`el-drawer` / `el-dialog` 默认 `appendToBody=false`，不传 `to` 的 Teleport 会挂到
当前父节点（影子根）→ 本来就在影子树里，不用管。

---

## 二、阴影树里的 DOM 结构（qiankun strictStyleIsolation）

```
HOST  div#__qiankun_microapp_wrapper_for_ai_platform__   ← 门户里的挂载点
 ├─ <qiankun-head>        ← 假 head，子应用的 <style> 被内联在这里
 ├─ <div id="root">       ← 空的！React 不渲染在这里
 └─ <div class="relative w-full">   ← React 真正的渲染目标（qiankun 的 container）
```

要点：

- `document.getElementById('root')` 在影子模式下**返回 null**（不穿透），
  所以挂载点会落到 qiankun 传的 `props.container` —— 它同样在影子树内，行为一致。
- 空的 `#root` 要 `display:none`（`#root:empty{display:none}`），否则它占着高度把容器撑溢出。
- React 18 的 `createRoot(container).render()` 会**清空容器内容** ——
  所以绝不能渲染到 `<qiankun-head>` 所在的容器上（CSS 会被一起删掉，页面全裸）。

---

## 三、自查清单

改完样式后在浏览器里跑这几条，任一不对就是踩坑了：

```js
// 在影子树里取变量
const host = document.querySelector('[id^=__qiankun_microapp_wrapper_for_ai_platform__]');
const sr = host.shadowRoot;
const cs = getComputedStyle(sr.querySelector('main'));

// ① 令牌有值
cs.getPropertyValue('--border');      // 不能是 ""
cs.getPropertyValue('--popover');     // 不能是 ""

// ② Tailwind 的 @property 兜底有值
cs.getPropertyValue('--tw-border-style');   // 必须是 "solid"

// ③ 描边真的画出来了
[...sr.querySelectorAll('*')].filter(e => parseFloat(getComputedStyle(e).borderTopWidth) > 0).length;  // > 0

// ④ 浮层在影子树内且不透明
sr.querySelector('[role=listbox]');    // 不为 null
getComputedStyle(sr.querySelector('[role=listbox]')).backgroundColor;   // 不能是 rgba(0, 0, 0, 0)
```

---

## 四、相关文件

| 文件 | 作用 |
|------|------|
| `cps-ai-platform-front/src/index.css` | `:root, :host` 令牌块 + Tailwind `@property` 兜底 + `.dark, :host(.dark)` |
| `cps-ai-platform-front/src/lib/portal-container.ts` | 浮层容器（`getRootNode()` 找 ShadowRoot）+ 变量同步到 documentElement 兜底 |
| `cps-ai-platform-front/src/lib/theme.ts` | 主题读取/落地/监听（不碰 documentElement 的 dark） |
| `cps-ai-platform-front/src/main.tsx` | 挂载点解析、主题落地、浮层容器登记 |
| `cps-ai-platform-front/src/components/ui/{select,dropdown-menu,popover,tooltip,dialog}.tsx` | 五个 Radix 浮层都传 `container={getPortalContainer()}` |
| `cps-cmdb-front/vite.config.ts` | `shadowDomRootVars()` 插件：构建产物里 `:root` → `:root,:host` |
| `cps-cmdb-front/src/teleport.ts` | element-plus 浮层锚点（挂在影子树内的应用根节点） |
| `cps-cmdb-front/src/main.ts` | 设置锚点 + 给 `ElSelect.props.appendTo` 打默认值补丁 |
| `cps-cmdb-front/src/icons.ts` | 资源类型图标（SVG）+ 拓扑节点卡片 |
