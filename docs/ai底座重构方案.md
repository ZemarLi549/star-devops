# AI 底座重构方案（v2）

> **状态：2026-12-15 已实施完成（P1~P5）**。实施结果见文末 §10。

> 依据：`docs/ai底座.md` 里列的五个上游组件（Spark Design / Studio / ReMe / Skills），
> 加上「生产级多实例高可用、用户会话隔离与记忆、Skill 统一管理与授权」的要求。
>
> 日期：2026-12-14　　适用范围：先落地 **CMDB 智能查询** 子应用，再推广到其它子应用。

---

## 0. 结论先行

**`docs/ai底座.md` 里列的能力全部可以做，而且大部分 AgentScope 2.0 已经原生做好了 —— 我们之前自己造的那部分要撤掉。**

三个关键判断：

1. **底座与能力管理平台应该合并**。AgentScope 2.0 的 Agent Service（`agentscope.app`）本来就是「运行时 + Skill/MCP Hub 管理」一体的，我们现在拆成 `cps-ai-base-service` + `cps-ai-admin-service` 是绕远了。
2. **不要二开 agentscope-studio**。它已归档、官方明确建议迁移到 2.0 内置 Web UI。要二开就二开 `@agentscope-ai/chat`（Spark Chat 组件库）。
3. **ReMe 记忆有现成中间件**。`agentscope.middleware.ReMeMiddleware` 已经封装好了，不用自己写记忆抽取与召回。

---

## 1. 上游能力盘点：我们手写的 vs 框架原生的

AgentScope 2.0.13 的 Agent Service 暴露 **97 个端点**，其中一大半就是「能力管理」：

| 我们手写的（要撤） | 框架原生（改用） | 对应端点 |
|---|---|---|
| 技能 zip 导入/导出 | `POST /workspace/skill/upload`（multipart：**manifest JSON + files 数组**，不是单个 zip） | 官方技能上传（我们的 zip 需解压后转成这个形态） |
| 技能目录物化 | `GET/POST /workspace/skill`、`/workspace/skill/from-library` | 框架管工作区 |
| MCP Server 注册表 CRUD | `GET /workspace/mcp`、`POST /workspace/mcp/from-library` | 框架管 MCP |
| 技能市场 | `/hub/skill`、`/hub/skill/{hub_id}/cards`、`.../install` | 官方技能市场 |
| MCP 市场 | `/hub/mcp`、`.../cards`、`.../install` | 官方 MCP 市场 |
| 手写对话面板 ChatPanel.vue | `@agentscope-ai/chat`（npm） | Spark Chat 组件库 |
| 手写「AI 智能底座」管理页 | 官方 Web UI（GitHub `examples/web_ui`）或基于 chat 组件二开 | — |
| Agent / 会话管理页 | `/agent/*`、`/sessions/*` | 框架原生 |
| 模型接入配置 | `/credential/*`、`/credential/schemas` | 框架原生 |
| 知识库/RAG | `/knowledge_bases/*`（13 个端点） | 框架原生 |
| 飞书通道 | `/channels/*`（11 个端点，含绑定/启停/会话） | 框架原生 IM 通道 |
| 定时任务 | `/schedule/*` | 框架原生 |
| 任务编排 SOP | `/sop/*`（7 个端点） | 框架原生 |

**我们必须自己做的只剩两件事**（因为平台的 RBAC 在 auth-all，框架不知道）：

| 自研部分 | 为什么框架做不了 |
|---|---|
| **授权下放**（`cmdb_ai_grant`：部门/角色/人员 → 能力） | 框架没有「谁能用哪个能力」的概念，它的 Skill/MCP 是全局可见的 |
| **平台账号贯通**（auth-all Token → `X-User-ID`） | 框架只认 `X-User-ID`，不认我们的 JWT |

---

## 2. 合并后的架构

```text
┌─ 业务子应用（先做 CMDB 智能查询）───────────────────────────┐
│ cps-cmdb-front (/cmdb/)                                     │
│   资源查询 / 拓扑 / 两大统计大盘  ← **纯数据界面，不带对话**  │
│        │  ① 工具：MCP        ② 数据范围：GET /api/cmdb/scope │
│        ▼                                                     │
│ cps-cmdb-service (:9070 领域接口 / :9071 MCP Server)         │
│   只提供「CMDB 领域能力」：资源、拓扑、统计 + 工具实现        │
└─────────────────────────────────────────────────────────────┘
                        ▲ 工具 / 知识
┌─ AI 能力平台（底座 + 管理台，合并为一个）──────────────────┐
│ cps-ai-platform-front (/ai-platform/)                        │
│   二开 @agentscope-ai/chat：对话 + Agent/会话 + Skill/MCP Hub │
│        ▼                                                     │
│ cps-ai-platform (:9073 业务 API + :8001 AgentScope app)      │
│   ├─ AgentScope app 官方能力（97 端点）                      │
│   │   /chat /sessions /agents /channels /schedule /sop       │
│   │   /hub/skill /hub/mcp       技能市场 / MCP 市场          │
│   │   /workspace/skill/upload   技能 zip 上传                │
│   │   /knowledge_bases/*        知识库(RAG)                  │
│   │   /credential/*             模型接入                      │
│   ├─ 我们的扩展（同一进程、同一个 FastAPI）                  │
│   │   · ReMeMiddleware         长期记忆（每用户目录）        │
│   │   · 授权中间件               grant → 未授权工具不进 schema │
│   │   · 平台账号贯通             auth-all Token → X-User-ID  │
│   └─ 生产形态：RedisMessageBus + MySQL + 共享工作区           │
└─────────────────────────────────────────────────────────────┘
```

**合并后的服务清单**

| 现在 | 改成 | 端口 |
|---|---|---|
| `cps-ai-base-service` + `cps-ai-admin-service` | **`cps-ai-platform`** | :9073（业务 API）+ :8001（AgentScope app） |
| `cps-ai-base-front` + `cps-ai-admin-front` | **`cps-ai-platform-front`** | `/ai-platform/` |
| `cps-cmdb-front` / `cps-cmdb-service` | 不变 | `/cmdb/` / :9070 :9071 |

---

## 3. 生产级多实例高可用（虚拟机形态：1 台 → 3 台）

> **部署形态：虚拟机直接部署**（systemd / docker compose），不引入 K8s。
> 现在 1 台，后续扩到 3 台。

### 3.1 三台机器怎么摆

```text
            ┌──────────────── 用户浏览器 ────────────────┐
            │  nginx/APISIX（任意一台，或独立 VIP）        │
            └──────┬─────────────┬──────────────┬────────┘
                   │             │              │   ← 粘性会话（见 3.3）
              VM-1 :8001    VM-2 :8001     VM-3 :8001   cps-ai-platform ×3
                   └─────────────┴──────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        │  MySQL（cmdb_ai）      Redis        共享存储(NFS) │
        │  agents/sessions/       消息总线      workspace/   │
        │  messages/grant         缓存          ReMe 记忆    │
        └───────────────────────────────────────────────────┘
```

| 组件 | 部署位置 | 说明 |
|---|---|---|
| `cps-ai-platform` | 3 台 VM，systemd 或 docker compose | 每台 :8001（AgentScope app）+ :9073（业务 API） |
| MySQL `cmdb_ai` | 现有 MySQL | agents/sessions/messages/grant |
| Redis | 现有 Redis | **消息总线**（`RedisMessageBus`）+ 权限缓存 |
| 共享存储 | NFS（3 台都挂同一份） | workspace 目录 + **ReMe 记忆目录** |
| nginx / APISIX | 任意一台（或独立 VIP） | 统一入口 `/api/ai-base/*`、`/api/ai/*` |

### 3.2 逐项改造

| 关注点 | 单机（现在） | 三台 | 框架支持 |
|---|---|---|---|
| 运行时状态 | MySQL `AsyncSQLAlchemyStorage` | 同左（本来就是共享的） | ✅ 已用 |
| 消息总线 | `InMemoryMessageBus` ⚠️ | **`RedisMessageBus`** | ✅ 框架自带 |
| 权限缓存 | auth-all `cache.type: local` ⚠️ | `cache.type: redis` | ✅ 已有 `RedisCacheStoreService` |
| 会话工作区 | 本地盘 | **共享 NFS**（比 K8s 容器简单） | ✅ `LocalWorkspaceManager` + 挂 NFS |
| **长期记忆目录** | 本地盘 | **共享 NFS**（同上，一起挂） | ⚠️ ReMe 是文件型 Markdown，**必须共享** |

> **唯一必须共享的是文件系统**：ReMe 记忆是 Markdown 文件、workspace 是技能目录，
> 3 台机器要挂**同一个 NFS**（或 rsync + 定时同步，但 NFS 更简单可靠）。
> 若不接受共享盘，可改用 `Mem0Middleware`（带向量库，天然共享，但要额外部署向量库）。

### 3.3 粘性会话（关键）

对话是 **SSE 长连接**：一次 `/chat` 请求要连续推几十秒。如果三台机器轮询负载均衡，
SSE 流的后续事件会找不到原来那台 → 流断掉。

**必须做会话粘性**，两种做法：

| 做法 | 说明 |
|---|---|
| nginx `ip_hash` | 按源 IP 固定 —— 简单，但同一出口 IP 的所有人会打到一台 |
| nginx `sticky`（cookie） | 按 cookie 固定 —— 推荐，nginx 商业版才有；开源可用 `hash $cookie_xxx consistent` |

同时框架侧的 `RedisMessageBus` 保证**跨实例**的消息投递（后台任务、channel 消息），两者互补。

### 3.4 灰度步骤

1. 1 台：先把 Redis 消息总线 + Redis 缓存 + 共享目录挂上（单台也用同一套配置，避免二次改造）
2. 第 2 台：加机器 → nginx 加 upstream + 粘性 → 观察
3. 第 3 台：同上 → 三台全量
4. 每次扩机器前先确认：**ReMe 记忆目录和 workspace 在 NFS 上**（否则新实例看不到旧记忆）

---

## 3.5 对话统一在平台做，CMDB 应用只做数据界面

**决定**：CMDB 智能查询子应用**不再单独做对话查询**。所有对话统一在 AI 能力平台里，
用户在平台里**选能力（skill / 插件 / MCP）**再问。

**为什么这样更好**
- 能力集中：CMDB 的资源问题、人效的问题、以后别的域的问题，都在同一个会话里
- 授权统一：平台按 `cmdb_ai_grant` 决定「你能用哪些能力」，不用在每个子应用里各写一套
- 界面统一：对话 UI 只需要维护一份（React 子应用），CMDB 应用保持纯数据界面

**框架的对应模型**（正好契合）

| 概念 | 框架里的载体 | 我们的用法 |
|---|---|---|
| 能力套餐 | **workspace**（`/workspace/skill` + `/workspace/mcp`） | 一个 workspace = 一组能力，如「CMDB 资源助手」= CMDB skill + CMDB 的 MCP Server |
| 人设 / 模型 | **Agent**（`/agent/*`，含 `system_prompt` + `chat_config.credential_id`） | 「CMDB 资源助手」这个 Agent 用我们的 system prompt + MiniMax 凭据 |
| 一次对话 | **Session**（`CreateSessionRequest.agent_id` + `workspace_id`） | 用户选 Agent/套餐 → 建 session → 对话 |

**「选择 CMDB skill 或插件」怎么落地**
1. 平台维护**能力套餐**（workspace）：内置「CMDB 资源助手」= `cmdb-resource-query` 等 skill + `cmdb-local` MCP
2. 用户进平台 → 列出**自己有权限的套餐**（按 `cmdb_ai_grant` 过滤）
3. 选套餐 → 建 session（绑定 workspace + agent）→ 对话
4. 平台在装配工具时再按 grant 裁剪一次（未授权的工具连 schema 都不进模型）

**CMDB 应用的退场动作**（已做）
- 删掉 `cps-cmdb-front` 里的 `ChatPanel.vue` 与对话面板 Tab
- 页面上留一个「去 AI 能力平台」的入口，跳到 `/ai-platform?skill=cmdb-resource-query`（带预选能力）

### 3.5.1 对话入口放哪：平台为主，子应用可嵌小助手

官方 WebUI 的形态本身就是**独立控制台**（自带登录页、品牌区、能力拓扑图、对话），
说明「对话集中在平台」是官方也在做的形态。我们定：

| 入口 | 形态 | 适合 |
|---|---|---|
| **平台页（主）** `/ai-platform` | 完整控制台：能力选择器 + 对话 + Agent/会话管理 + Skill/MCP Hub | 主要工作面、跨域提问 |
| **子应用内嵌助手（辅）** | 同源 `<iframe src="/ai-platform?embed=1&skill=xxx">` 挂在子应用侧边抽屉 | 看着资源/拓扑就地追问，不跳走 |

**为什么用 iframe 而不是 qiankun 再挂一次**
- qiankun 的沙箱是**单例**：同一个 React 子应用被两个地方同时挂载会状态打架
- iframe 天然隔离，各页各一份实例
- **同源**（都在 `/ai-platform/` 下）→ iframe 里能直接读同一个 `localStorage.userinfo`（token 共享），
  也能共用同一份会话（`cmdb_ai.sessions`），不会变成两套对话

**会话怎么共享**：iframe 里的平台页面按 `session_id` 打开已有会话；子应用跳转时带上 `?session_id=`。
平台页面与子应用内嵌助手读写的是**同一张 sessions 表**。

---

## 4. 用户会话隔离与记忆

| 维度 | 实现 | 隔离粒度 |
|---|---|---|
| 会话 | `/sessions/*` + `X-User-ID` | 每个用户独立会话列表 |
| 工作区 | `IsolationPolicy.PER_USER` | 每用户一个目录 |
| 长期记忆 | `ReMeMiddleware(workspace_dir=<per-user>)` | 每用户一份 Markdown 记忆 |
| 知识库 | `/knowledge_bases/*` | 按用户/团队授权 |
| 工具可见性 | 授权中间件 | 未授权工具**连 schema 都不进模型** |

**记忆链路**：对话 → ReMe 中间件抽取事实 → 存成 Markdown → 下次会话 `reme_search` 召回。
按用户分目录就不会串味。

---

## 5. Skill 统一管理与授权

```
管理面（框架）                     授权面（我们）
/hub/skill            技能市场      cmdb_ai_grant
/workspace/skill/upload  zip 上传      subject_type = dept | role | user
/workspace/skill/from-library 从库安装   subject_id / target_code / scope
```

- **技能本体**由框架统一管理：上传（zip）、从市场安装、按工作区装载。
- **授权**只有我们能做：框架的技能是全局可见的，平台要求「谁能用哪些能力」由 auth-all 的部门/角色/人员体系决定。
- 落地方式：在 `extra_agent_tools` 工厂里按 `grant` 裁剪工具集合 —— 与现在的实现一致，只是框架变了。

---

## 6. IM 集成（飞书）—— 框架原生，我们只补授权层

**框架已经内置飞书通道**：`agentscope.app.channel.FeishuChannel`

| 能力 | 实现 |
|---|---|
| 传输 | `lark_oapi.ws.client` → **WebSocket 长连接，不需要登记回调地址**（正是我们之前自己设计的那套） |
| 凭据 | `app_id` + `app_secret`（框架的 `Channels.Credentials`） |
| 消息处理 | `P2ImMessageReceiveV1` → 走框架的 channel 网关 → `/chat` 同一套对话链路 |
| 管理端点 | `/channels/*`（创建 / 启停 / 绑定 / 状态 / 会话，共 11 个） |
| 同类 | `DingTalkChannel`、`DiscordChannel` 也内置了 |

**我们的三张表怎么处理**

| 我们的表 | 框架对应 | 结论 |
|---|---|---|
| `cmdb_feishu_channel` | `/channels` + `/channels/bindings` | **迁到框架**，DB 只留 `app_secret_ref` 引用（明文走框架的 `/credential/`） |
| `cmdb_feishu_grant` | **无对应** | **保留**。授权下放：哪个部门/人员能用哪个通道、能用哪些技能、数据范围多大 —— 框架没有 RBAC 概念 |
| `cmdb_feishu_identity` | `/channels/bindings` 部分覆盖 | **保留**。框架有 `channel_user_id`（飞书侧 user_id），但「飞书账号 → 平台账号」的映射要我们做 |

**消息链路**

```text
飞书消息
  → FeishuChannel（长连接，3 台机器都可以收）
  → 框架按 channel_user_id 分发
  → 我们查 cmdb_feishu_identity：飞书 open_id → 平台账号
  → 用平台账号查 cmdb_ai_grant：可用能力 + 数据范围
  → 与网页对话同一条链路（/chat + 同样的工具装配与授权裁剪）
```

> **多实例注意**：3 台机器都会建立飞书长连接，**同一个 app 的消息只会到其中一台**，
> 框架的 channel 网关负责去重与路由；但我们的 `cmdb_feishu_identity` 映射必须在**共享的 MySQL** 里，
> 否则 A 台收到消息、B 台处理不了。现有设计已经是共享库 ✓。

## 7. 管理界面：二开 `@agentscope-ai/chat`，做成独立 React 子应用

> ### ⚠️ 先说一个实测结论：官方 WebUI 有**两代，协议不通用**
>
> | | 1.0 代 | **2.0 代（我们要的）** |
> |---|---|---|
> | 运行时 | `agentscope-runtime`（pip `agentscope-runtime` 1.1.6） | **`agentscope.app`（Agent Service，97 端点）** |
> | 协议 | `/process`（SSE） | `/chat` + `/sessions` + `/agent` … |
> | WebUI | `@agentscope-ai/chat` 的 `agentscope-runtime-webui` | GitHub `examples/web_ui`（pnpm monorepo：frontend + backend，全 TS） |
> | 依赖的 agentscope | **1.0.x**（要 `ToolUseBlock`/`ImageBlock`） | **2.0.x**（`ToolCallBlock`/`ContentBlock`） |
>
> **实测**：P0 起了 `agentscope web agent.py`（runtime + WebUI），WebUI 正常跑起来，
> 但 `/process` 一调就报
> `cannot import name 'ToolUseBlock' from 'agentscope.message'` ——
> runtime 1.1.6 的依赖声明是宽松的 `agentscope>=1.0.14`，pip 装了 2.0.13，
> 而 runtime 实际要的是 **1.0.x 的消息块 API**。
>
> **结论**：我们底座用的是 2.0 代的 `agentscope.app`，
> 所以要对齐的是 **2.0 代的 `examples/web_ui`**，不是 npm 上那个 runtime WebUI。
> 二开目标二选一：
> - **A（推荐）**：`@agentscope-ai/chat` **组件库** + 我们自己的 React 子应用
>   （只要「对话 + 会话列表 + 能力选择器」三块，工作量可控）
> - **B**：直接 fork `examples/web_ui` 的 frontend（整个 app，改造量大但功能全）
>
> POC 参考实现留在 `cps-ai-base-service/runtime_poc/agent.py`（runtime + CMDB MCP 的最小打通）。

**决定**：二开 `@agentscope-ai/chat`（Spark Chat 组件库），并**把它做成独立的 React 微应用**，
用 qiankun 挂进宿主 —— 这样 React/Vue 的框架冲突就不存在了（各是各的子应用，qiankun 隔离运行时与样式）。

```text
宿主 cps-basic-app-front (Vue3 + Element Plus)
  ├── /cmdb/        cps-cmdb-front        (Vue3)   CMDB 智能查询
  ├── /ai-platform/ cps-ai-platform-front (React)  AI 能力平台 ← 二开 Spark Chat
  ├── /ai-productivity/                    (Vue3)   AI 人效
  └── /observe-alarm/                      (Vue3)   告警
```

| 决策 | 说明 |
|---|---|
| 框架 | React 18 + Vite + `vite-plugin-qiankun`（与 `cps-ai-productivity-front` 同一套模式） |
| 组件 | `@agentscope-ai/chat`（对话）+ `@agentscope-ai/design`（设计体系） |
| 接入 | qiankun 子应用，`base: "/ai-platform/"`，宿主注册 `PROJECT_MAP.AI_PLATFORM` |
| 后端 | 全部走 `/api/ai-base/*`（底座）+ `/api/ai/*`（平台业务 API），与 AgentScope app 的 `/chat` 对接 |
| CMDB 应用 | **不做对话**（见 §3.5），只留一个「去 AI 平台问」的跳转入口 |

> **样式隔离**：qiankun 的 `sandbox.strictStyleIsolation` 会隔离微应用样式，
> 但 Spark 的 CSS-in-JS 仍要确认不外泄到宿主（`experimentalStyleIsolation` 更严格）。
> 这点要在 P2 开工时先做 POC 验证。

**不选的**：
- ❌ 二开 agentscope-studio —— 已归档、官方明确不再维护，功能已并入 2.0 内置 Web UI
- ⚠️ 直接用官方 `examples/web_ui` —— 只作参考实现（它不在 pip 包里，是独立应用不是组件库）

---

## 8. 落地计划（先 CMDB 智能查询）

| 阶段 | 做什么 | 产出 |
|---|---|---|
| **P0** | 装 `agentscope-runtime` / `reme-ai[core]`；起一个官方的 Agent Service + Web UI，确认接口形态 | 能跑的官方 WebUI |
| **P1** | 建 `cps-ai-platform`（合两个服务），换 `RedisMessageBus`，接 ReMeMiddleware；授权中间件从 `cmdb_ai_grant` 裁剪工具 | 底座合一 + 记忆 + 授权 |
| **P2** | `cps-ai-platform-front`：用 `@agentscope-ai/chat` 二开（对话 + Agent/会话 + Skill/MCP Hub） | 统一管理台 |
| **P3** | CMDB 查询页**去掉对话面板**，改成跳平台的入口；CMDB 能力在平台里注册成「能力套餐」；数据范围仍走 `GET /api/cmdb/scope` | CMDB 子应用全量切到新底座 |
| **P4** | 生产化：Redis 消息总线 + K8s/Docker 工作区 + 共享记忆卷 + auth-all 缓存切 redis | 多实例 HA |
| **P5** | 飞书通道接框架的 `FeishuChannel`（长连接）；`cmdb_feishu_channel` 迁到 `/channels`，`cmdb_feishu_grant`/`_identity` 保留作授权与身份映射（见 §6） | IM 入口 |

---

## 9. 需要确认的三个点

1. **记忆的存储形态**：ReMe 文件型（要共享卷）还是 Mem0 向量库（天然共享、要额外部署）？倾向先上 ReMe + 共享卷。
2. **技能包格式**：框架的 `/workspace/skill/upload` 收的是 `manifest`（`{entries:[{path,size}]}`）+ `files` 数组，**不是一个 zip**。
   我们的 zip（`<code>/SKILL.md` + 附带文件）需要解压后转成这个形态 —— 写个转换器即可，zip 本身作为「分发格式」保留（对齐 Dify/Coze 生态）。
3. **前端框架冲突**：Spark Chat 是 React + Ant Design，我们的 qiankun 微应用是 Vue 3 + Element Plus。**跨框架不能直接复用组件**——要么把对话面板做成独立 React 子应用，要么只用它的设计规范。**这是 P2 最大的风险点。**


---

## 10. 实施结果（2026-12-15）

### 10.1 落地的东西

| 原来 | 现在 |
|---|---|
| `cps-ai-base-service`（:9073）+ `cps-ai-admin-service`（:9072） | **合并成 `cps-ai-platform`**（:9073 业务 API + :8001 AgentScope app，同进程两线程） |
| `cps-ai-base-front` + `cps-ai-admin-front` | **合并成 `cps-ai-platform-front`**（React + Vite + qiankun，`/ai-platform/`） |
| CMDB 查询页里的对话面板 | **删除**，改成「去 AI 能力平台」跳转（对话统一在平台做） |

**目录**

```
cps-ai-platform/          后端：底座 + 治理合一
├── ai_platform/
│   ├── service.py         Tornado：/api/ai-base/*（运行时）+ /api/ai/*（治理）
│   ├── runtime.py         模型 / 工具装配（授权裁剪）/ 对话（SSE）
│   ├── agent_app.py       AgentScope app（Redis 消息总线 + MySQL + 工作区）
│   ├── capabilities.py    能力目录 + 能力套餐（按授权裁剪）
│   ├── workspace.py       工作区物化（skills / tools.json / KNOWLEDGE.md）
│   ├── memory.py          ReMe 长期记忆（每用户一个目录）
│   ├── feishu.py          飞书通道同步到框架 /channels + 身份映射
│   └── repository.py      cmdb_ai 访问 + 跨域调用 CMDB 域
└── scripts/test_ai_platform.py   自测 27 项

cps-ai-platform-front/     前端：React 子应用，二开 @agentscope-ai/chat
└── src/tabs/{Chat,Capability,Workspace,Session}Tab.tsx
```

### 10.2 关键实现点

| 主题 | 实现 |
|---|---|
| **授权裁剪** | 工具与技能的可见性都由 `cmdb_ai_grant` 决定：未授权的工具**连 schema 都不进模型**；判定委托 CMDB 域的 `/api/cmdb/scope`（部门归属是平台 RBAC 的语义） |
| **能力套餐** | `GET /api/ai-base/capabilities?account=` 返回该用户被授权的技能/工具/MCP，前端用它渲染能力选择器 |
| **多实例** | `RedisMessageBus` 替掉 `InMemoryMessageBus`（框架自带）；auth-all 权限缓存 `local → redis`；工作区与 ReMe 记忆目录要挂**共享存储** |
| **长期记忆** | `ReMeMiddleware`（框架现成中间件），每用户一个 `workspace/memory/<user>` 目录 |
| **飞书** | 框架的 `FeishuChannel`（`lark_oapi.ws` **长连接**，不用登记回调地址）；平台侧保留 `cmdb_feishu_channel/grant/identity` 三张表（授权与身份映射），`POST /api/ai/feishu/sync` 负责同步到框架 |
| **工作区物化** | 平台进程内直接物化（治理 API 与运行时同进程，不用跨 HTTP 通知） |

### 10.3 踩到的坑

1. **`reme-ai[core]` 会把 agentscope 降级到 2.0.4**（它 pin 了 `agentscope==2.0.4`），
   而我们的底座需要 2.0.13（`AsyncSQLAlchemyStorage` 在 2.0.4 里没有）。
   → 装 `reme-ai` 时用 `--no-deps`，再单独补它其它依赖（aiofiles/croniter/fastmcp/…），**别装 core extra**。
2. **Spark Chat 的 `onUpload` 必须显式给 `[]`**。组件内部对 props 的安全取值在出错时返回 `{}`
   而不是 undefined，接着 `onUpload.map(...)` 抛错 → 拿到 `{}` → 后面 `l.some(...)` 报
   `l.some is not a function`，整个对话区白屏。
3. **消息增改要走 ref**（`chatRef.current.getMessages()/setMessages()`），
   `useMessages` / `useSessionList` 这些 hook 只能在 ChatAnywhere 内部（Provider 上下文）用。
4. **`@agentscope-ai/chat` 漏声明了 `lucide-react` 依赖** —— 自己装上，否则打包报
   `Rollup failed to resolve import "lucide-react"`。
5. **官方 WebUI 分两代，协议不通用**：npm 上的 `agentscope-runtime-webui` 是 **1.0 代**
   （`agentscope-runtime` + `/process` 协议 + 要 `ToolUseBlock`），
   我们底座用的是 **2.0 代**（`agentscope.app` + `/chat` 协议 + `ToolCallBlock`）。
   对齐的应该是 GitHub 的 `examples/web_ui`，或直接用 `@agentscope-ai/chat` 组件库自己搭。

### 10.4 自测

| 套件 | 结果 |
|---|---|
| `cps-ai-platform/scripts/test_ai_platform.py` | 27/27 |
| `cps-cmdb-service/scripts/test_ai_layer.py` | 23/23 |
| `cps-cmdb-service/scripts/test_agent_loop.py` | 14/14 |
| `auth-all/doc/department-e2e-test.py` | 26/26 |
| 浏览器端到端（headless Chrome + CDP） | 三个子应用加载无异常；对话 SSE 流式渲染出「订单中心主岗 admin / 备岗 hmwang24」 |

### 10.5 还没做的

- **飞书真机联调**：需要飞书自建应用的 `app_id` / `app_secret`（同步逻辑已就位，
  缺凭据时同步会明确返回「缺少 app_id/app_secret，未同步」）。
- **三台机的实际部署**：配置与脚本都按「虚拟机 + 共享 NFS + Redis + MySQL」准备好了，
  但只在本机跑过一套。
- **CMDB 查询页的对话入口**目前是跳转到平台（带 `?skill=cmdb-resource-query` 预选），
  还没做「子应用内嵌小助手（同源 iframe）」的形态。


---

## 11. 数据库换成 PostgreSQL（2026-12-15）

整套（auth-all + CMDB 域 + AI 平台）从 MySQL 迁到 **PostgreSQL 14**：

```
postgresql://postgres:lzx666666@192.168.32.128:5432/aiops_resource   平台 RBAC + CMDB 资源
postgresql://postgres:lzx666666@192.168.32.128:5432/cmdb_ai           AI 能力层 + AgentScope 框架表
```

### 11.1 迁移怎么做的

`scripts/mysql_to_pg.py`（幂等，可重复跑）：
1. 读 MySQL 的 `SHOW CREATE TABLE` → 转 PG DDL
   （`AUTO_INCREMENT`→`IDENTITY`、`tinyint(1)`→**`boolean`**、`datetime`→`timestamp`、
   `longtext`→`text`、`json`→`jsonb`、inline `KEY`→独立 `CREATE INDEX`、外键延后建）
2. 逐表导数据（布尔列 0/1 → True/False）
3. **重置 IDENTITY 序列** —— 不重置的话下一次插入会撞上已迁移数据的主键
4. 框架表（agents/sessions/messages…）**不迁**，让 AgentScope 的
   `AsyncSQLAlchemyStorage(create_tables=True)` 在 PG 里自己建（它的 mappers 本来就是 PG 方言）

### 11.2 各处要改什么

| 位置 | 改动 |
|---|---|
| `auth-all/pom.xml` + `starter/pom.xml` | 加 `org.postgresql:postgresql`。**starter 必须直接声明** —— jar 插件的 `Class-Path` 是按模块自身依赖生成的，传递依赖进不去 |
| `auth-all/*application.yaml` | `driver-class-name: org.postgresql.Driver` + `jdbc:postgresql://...:5432/aiops_resource` |
| `cps-cmdb-service/cmdb/repository.py` | 加 `postgres` 分支（psycopg2）；`_dialect_from_conn` 认 `psycopg2`；**所有 `== "mysql"` 的判断要带上 `postgres`** |
| `cps-ai-platform/ai_platform/repository.py` | 同上 |
| `cps-ai-platform/ai_platform/agent_app.py` | `mysql+aiomysql://` → **`postgresql+psycopg://`**（SQLAlchemy 的 PG 异步驱动是 psycopg3） |
| SQL 里的布尔比较 | `isvalid = 1` → **`isvalid = TRUE`**（PG 里 boolean 不能和 integer 比；`= TRUE` 在 MySQL 上也兼容） |
| `auth-all/doc/department-e2e-reset.sh` | `mysql` CLI → `psql` |

### 11.3 踩到的坑

1. **PG 只监听 192.168.32.128:5432，不听 127.0.0.1** —— 配置里的 host 必须是 `192.168.32.128`。
2. **IDENTITY 序列不会跟着迁移的数据走** —— 必须 `setval(seq, max(id)+1)`，否则第一次插入就撞主键。
3. **boolean ≠ integer** —— MySQL 的 `tinyint(1)` 转成 PG `boolean` 后，
   老的 `WHERE isvalid = 1` 直接报 `operator does not exist: boolean = integer`。
   （`tinyint(1)` 必须转 boolean 而不是 smallint —— MyBatis-Plus 要把它映射成 Boolean，
   转成 smallint 会变成 Integer，Java 侧直接类型不匹配。）
4. **jar 插件的 Class-Path 只按模块自身依赖生成** —— PG 驱动只加在
   `resource-manager-service` 里的话，`java -jar` 启动会 `ClassNotFoundException: org.postgresql.Driver`。
5. **AgentScope 框架表在 PG 里是空的** —— 迁移跳过了框架表，
   所以官方 WebUI 里 agent 列表是空的，需要重新建 agent 与模型凭据。

### 11.4 迁移后的验证

| 套件 | 结果 |
|---|---|
| 部门 RBAC e2e（PG） | 26/26 |
| AI 能力平台自测 | 28/28 |
| CMDB AI 层自测 | 23/23 |
| Agent 闭环自测 | 14/14 |
| 对话（SSE + MCP 工具调用） | 通 |

### 11.5 三台机的部署形态（虚拟机，不是 K8s）

```text
        nginx / APISIX（任意一台或独立 VIP）
                  │  粘性会话（SSE 长连接必须）
     ┌────────────┼────────────┐
  VM-1        VM-2        VM-3
 cps-ai-platform ×3（:9073 + :8001）
     └────────────┼────────────┘
        MySQL→PG │ Redis │ 共享 NFS
                  └── workspace / 能力包 / ReMe 记忆（必须三台共享）
```

**共享 NFS 是硬要求**：ReMe 的记忆是文件型 Markdown、workspace 是技能目录，
不共享就会出现「A 台写的记忆 B 台读不到」。
