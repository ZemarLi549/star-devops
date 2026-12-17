# 浮窗 AI 助手（把 AI 能力平台的对话嵌进任意页面）

> 目标：AI 能力平台的对话页，做成一个**右下角浮窗**，一行代码就能加进
> CMDB 智能查询、以后任何应用页面。
>
> 实现：`cps-ai-widget/ai-widget.js`（框架无关的原生 JS）+ AI 能力平台的 `?embed=1` 嵌入模式。

---

## 1. 接入方式（一行）

```html
<!-- 宿主页面（CMDB 子应用、以后别的页面都行） -->
<script src="/ai-widget.js"></script>
```

**已接入**：`cps-basic-app-front/index.html`（**门户**）——
挂在门户上 = 整个平台每个页面都能用（子应用被 qiankun 嵌进来时也生效）。

> ⚠️ 不要把脚本放进**子应用**的 index.html：qiankun 沙箱里执行入口 HTML 的外部 script
> 不可靠（元素会被挂进 shadow root，fixed 定位也跟着错位）。
> 跨应用的小组件统一由门户加载。

可选参数：

| 属性 | 默认 | 说明 |
|---|---|---|
| `data-ai-widget-src` | `/ai-platform/index.html?embed=1` | 浮窗里打开的地址 |
| `data-ai-widget-title` | `AI 助手` | 按钮与浮窗标题 |
| `data-ai-widget-open` | `0` | `1` = 默认展开 |
| `data-ai-widget-width` / `-height` | `460` / `640` | 浮窗尺寸（px） |

```html
<script src="/ai-widget.js" data-ai-widget-title="CMDB 助手" data-ai-widget-open="1"></script>
```

## 2. 工作方式

```
宿主页面（CMDB）
  └─ 右下角「AI 助手」按钮（fixed，高 z-index）
       └─ 点击 → 展开面板（iframe）
            └─ iframe → /ai-platform/index.html?embed=1
                 ├─ 隐藏会话/Agent 侧栏（浮窗宽度有限）
                 ├─ 隐藏左侧图标栏
                 └─ 右上角「×」→ postMessage('ai-widget:close') → 浮窗收起
```

- **同源**：浮窗脚本、门户、子应用都在 nginx :80 下，同源 →
  iframe 里直接能读 `localStorage.userinfo` 的 token，不用传参；
- **状态**：展开/收起记在 `localStorage.ai_widget_open`，刷新还在；
- **可拖动**：按住「AI 助手」胶囊可以拖到屏幕任意位置，
  位置记在 `localStorage.ai_widget_pos`（视口坐标），刷新还在；
  **双击按钮**恢复右下角默认位置；
- **浮窗跟着按钮走**：往哪边开、往上下哪个方向开、面板多高，
  都按按钮当前位置和可用空间实时算，不会跑出屏幕外；
- **调试**：`window.__aiWidget.setOpen(true/false)`、`window.__aiWidget.resetPos()`。

### 拖动的实现要点

- 用 **pointer 事件**（鼠标 / 触屏一套代码）+ `setPointerCapture`，
  按钮上加 `touch-action:none`，避免移动端拖动变成滚页面；
- **4px 阈值**：位移小于 4px 算点击（打开/收起），超过才算拖动 ——
  否则每次想点开面板都会误触发拖动；
- 拖完把 `suppressClick` 置位，把紧随其后的那次 `click` 吃掉；
- 拖动时把根节点从「`right/bottom` 定位」切成「`left/top` 定位」，
  才能自由摆放；`resetPos()` 再切回去；
- 窗口尺寸变化时把按钮夹回可视范围；
- `boot()` 里**先恢复位置、再开面板** —— 面板的展开方向是按按钮最终位置算的，
  顺序反了会出现「刷新后面板跑到屏幕外」。

## 3. AI 能力平台的嵌入模式（`?embed=1`）

`cps-ai-platform-front/src/lib/embed.ts`：

| 行为 | 代码位置 |
|---|---|
| 判定嵌入 | `isEmbed`（读 `location.search`） |
| 隐藏会话/Agent 侧栏 | `pages/chat/index.tsx` 的 `!isEmbed ? <Sidebar/> : null` |
| 隐藏左侧图标栏 | `components/layout/AppLayout.tsx` 的 `standalone && !isEmbed` |
| 右上角关闭按钮 | `pages/chat/index.tsx` → `notifyHostClose()` → `postMessage` |
| 根容器高度 | 嵌入时 `h-full`（独立跑才 `h-screen`） |

另外给路由加了兜底 `path: '*' → /chat`，
这样直接打开 `/ai-platform/index.html` 也能进对话页（浮窗就靠这个地址）。

## 4. nginx

```nginx
# 浮窗脚本
location = /ai-widget.js {
    alias /home/kali/ai_study/star-devops/cps-ai-widget/ai-widget.js;
    add_header Cache-Control "no-cache";
}
```

> ⚠️ **样式别往 `document.head` 里塞**：在 qiankun 沙箱里 `document` 可能是被代理过的，
> `appendChild` 到 head「成功」但元素并不在真实文档里 → 样式一条都不生效
> （浮窗会变成普通块级元素跑到底部）。所以脚本把 `<style>` 挂在**自己的根节点**上，
> 定位还额外用内联样式兜底。

## 5. 加到别的应用页面的步骤

1. 宿主页面的 `index.html`（或任意模板）加一行 `<script src="/ai-widget.js"></script>`；
2. 重新 build 该前端（脚本是外部文件，**不用**重新 build AI 平台）；
3. 验证：页面右下角有「AI 助手」按钮 → 点击 → 面板里能对话（要有 token，登录过门户即可）。

> 子应用要注意：qiankun 会执行子应用入口 HTML 里的 `<script>`，
> 所以子应用里加的这行脚本会在**门户页面**里执行（一次），符合预期。

## 6. 子应用侧要做的三件事（AI 能力平台）

| 改动 | 位置 | 目的 |
|---|---|---|
| `?embed=1` 嵌入模式 | `src/lib/embed.ts` | 判定浮窗形态 |
| 隐藏会话侧栏 / 左侧图标栏 | `pages/chat/index.tsx`、`components/layout/AppLayout.tsx` | 浮窗里只留对话区 |
| 右上角「×」 | `pages/chat/index.tsx` → `notifyHostClose()` | `postMessage('ai-widget:close')` 给宿主，宿主收起浮窗 |
| 路由兜底 `path: '*'` | `src/App.tsx` | 直接打开 `/ai-platform/index.html`（浮窗 iframe 用的地址）也能进对话页 |

## 7. 已知限制

- 浮窗里的对话**跟随当前登录用户**（同源共享 token），没有单独的会话隔离；
- 浮窗宽度有限，只保留对话区（会话/Agent 选择在完整的 AI 平台页面里做）；
- iframe 里的 AI 平台页会走一次 `/api/ai-base/*`（经网关统一鉴权）。
