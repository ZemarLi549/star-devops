# AI 底座平台：高可用部署 + 多用户会话隔离

> 范围：`cps-ai-platform`（AI 能力平台 = 底座运行时 + 能力治理合一，:9073）、
> 它内嵌的 AgentScope app（:8001）、以及依赖的 PG / Redis / 工作区目录。
> 相关：`docs/统一鉴权应用侧适配.md`（网关统一鉴权）、`docs/APISIX网关部署.md`（网关）、
> `docs/Nacos自动注册Demo.md`（服务注册）。

---

## 0. 先回答三个问题

| 问题 | 答案 |
|---|---|
| **ai_base 是 ai_admin 的后端吗？** | **是同一个进程**。`/api/ai-base/*`（底座运行时：对话/范围/装配/工作区）和 `/api/ai/*`（能力治理：Skill/MCP/插件/授权/飞书）都打到 **:9073 的同一个 `cps-ai-platform`**。历史上是 ai-base-service / ai-admin-service 两个服务，后来合并了（见 `docs/ai底座重构方案.md`）。两个路由在网关里是两条，但后端是一个。 |
| **源码在哪、怎么部署的？** | 源码：`cps-ai-platform/`（Python，`ai_platform/` 包）+ `cps-ai-platform-front/`（React 前端）。后端用 `scripts_dir/start-cp-ai-platform.sh` 起（宿主机进程，:9073），前端构建产物由 nginx 发在 `/ai-platform/`。 |
| **生产有高可用吗？** | **目前没有**：单进程、单实例、没有做多副本。底座本身已经具备横向扩展的**底子**（会话/消息/凭据在 PG、消息总线在 Redis），但**工作区文件在本地磁盘**，不共享 → 直接起多副本会出问题。下面的第 3 节给出补齐方案。 |

---

## 1. 现状盘点

| 组件 | 端口 | 状态放在哪 | 能不能多副本 |
|---|---|---|---|
| `cps-ai-platform` 主服务 | 9073 | 无状态（每次请求现建 Agent） | ✅ 可以（前提见第 3 节） |
| AgentScope app（框架运行时） | 8001 | agents/sessions/messages/mcps/skills/credentials → **PG `cmdb_ai`** | ✅ 可以 |
| 消息总线 | — | **Redis**（`redis.enabled=true` 时启用） | ✅ 需要 Redis 高可用 |
| 长期记忆（ReMe） | — | **本地文件** `AI_MEMORY_DIR/<用户目录>` | ❌ 必须共享存储 |
| 工作区（技能物化 / agent 工作区） | — | **本地文件** `AI_WORKSPACE/`（skills/、tools.json、knowledge/、agents/<用户>） | ❌ 必须共享存储 |
| 模型凭据 | — | PG（框架存储） | ✅ |
| 权限/数据范围 | — | PG `aiops_resource` + CMDB 域 :9070 | ✅ |

> 结论：**PG 里的状态天然共享；文件里的状态是当前唯一的横向扩展障碍。**

---

## 2. 多用户隔离：现在做到了什么

| 隔离维度 | 现状 | 代码位置 |
|---|---|---|
| **登录身份** | 网关验签后注入 `X-User-Id`/`X-Account`；平台按 `Token` 头解析出账号 | `ai_platform/service.py` 的 `current_account()` / `require_account()` |
| **数据范围（能看哪些资源/能力）** | 按账号算 scope（管理员=全部 / 部门=本部门及子部门 / 普通用户=本人主备岗），并据此**裁剪可用工具**（未授权的工具连 schema 都不进模型） | `runtime.resolve_allowed()` + CMDB 域 `fetch_scope()` |
| **长期记忆** | **每用户一个目录** `AI_MEMORY_DIR/<safe_user_id>/` | `ai_platform/memory.py` 的 `build_memory_middleware()` |
| **Agent 工作区** | 框架的 `LocalWorkspaceManager(isolation=IsolationPolicy.PER_USER)` → `AI_WORKSPACE/agents/<user>/` | `ai_platform/agent_app.py` |
| **会话/消息** | AgentScope 的 session/message 落在 PG，**按 session 维度**（框架侧带 user_id） | AgentScope `AsyncSQLAlchemyStorage` |
| **对话（平台自带那条链路）** | **每次请求现建一个 Agent**，历史靠调用方传 `history`；跨请求的"记住什么"由 ReMe 目录承担 | `ai_platform/runtime.py` 的 `chat()` |

### 还差的（要上多用户之前必须补）

1. **会话列表没有按用户过滤**：`/api/ai-base/session/*` 是代理到框架的，
   框架按 `user_id` 存会话，但**平台侧没有强制把当前账号绑定到 session 的 user_id** →
   理论上 A 用户可能看到 B 用户的会话（取决于框架 app 的鉴权方式）。
   → 上线前要加一层「session 的 user_id 必须等于当前账号」的校验。
2. **共享目录里的技能/知识是全局的**：`AI_WORKSPACE/skills/`、`tools.json`、`knowledge/`
   是平台级物化产物（所有用户共享同一份）—— 这是**设计如此**，不是隔离漏洞；
   但要确认里面不含用户数据。
3. **对话链路本身无状态**：多副本时同一个用户的两次对话可能落在不同副本 →
   ReMe 记忆目录共享后仍能"记住"，但**上下文（history）要前端自己带**，
   否则多副本之间会"断片"。建议前端把 history 存会话里（走 PG）而不是留在内存。

---

## 3. 高可用部署方案

### 3.1 目标架构

```
                      ┌──────────────────────────────┐
 浏览器 ──> nginx :80 ─┤ 静态资源 + /api /auth 反代    │
                      └───────┬──────────────┬───────┘
                              │              │
                     ┌────────▼─────┐  ┌─────▼──────────────┐
                     │ APISIX ×N    │  │  AI 平台前端(静态)  │
                     │ (统一认证)   │  └────────────────────┘
                     └────┬─────┬───┘
                          │     │        ← 负载均衡（轮询即可，聊天是无状态的）
              ┌───────────▼─┐ ┌─▼──────────────┐
              │ 平台实例 A  │ │ 平台实例 B ...  │   :9073（每副本一个进程）
              │ AgentScope  │ │ AgentScope      │   :8001（每副本一个，同进程内线程）
              └──────┬──────┘ └──────┬─────────┘
                     │               │
        ┌────────────▼─────┐  ┌──────▼──────────┐  ┌────────────────┐
        │ PG cmdb_ai (主备) │  │ Redis (哨兵/集群)│  │ 共享存储 NFS   │
        │ 会话/消息/凭据    │  │ 消息总线          │  │ 工作区+记忆目录 │
        └──────────────────┘  └─────────────────┘  └────────────────┘
```

### 3.2 每个组件的落地要求

| 组件 | 要求 |
|---|---|
| **AI 平台实例** | 多副本；**必须挂同一个共享存储**给 `AI_WORKSPACE` 和 `AI_MEMORY_DIR`；`AI_API_KEY` 每个副本都要有（密钥只从环境变量注入） |
| **PG** | 主备 + 自动故障转移；连接串用 VIP/域名（不能写死 IP） |
| **Redis** | 哨兵或集群；密码、DB 号一致；`redis.enabled=true`（多副本时它就是消息总线，单副本也建议开着，免得二次改造） |
| **APISIX** | 多副本 + etcd（配置天然共享）；Admin API 仍只对运维网段开放 |
| **nginx** | 静态资源 + `/api`、`/auth` 反代到网关；**不要再直连 :9073**（否则绕过统一认证） |
| **Nacos** | 服务注册（`cps-ai-platform`）+ 配置中心；网关的 upstream 切 `discovery_type: nacos` 后实例列表自动跟着 Nacos 走 |

### 3.3 关键环境变量（多副本必须统一）

```bash
# 共享存储（多副本时必须指向同一份，且是共享文件系统）
# 完整清单（含 PG/Redis/Nacos/密钥/AgentScope 的坑）见 §7.3
export AI_WORKSPACE=/mnt/nas/ai-workspace
export AI_MEMORY_DIR=$AI_WORKSPACE/memory

# 存储 / 总线
export AI_DB_HOST=<PG VIP>          # 不要写死 192.168.32.128
export AI_DB_NAME=cmdb_ai
export REDIS_HOST=<Redis VIP>
export REDIS_PASSWORD=***

# 运行时依赖（都指向同一批服务）
export AUTH_BASE_URL=http://auth-all:9004
export CMDB_BASE_URL=http://cmdb:9070
export AGENTSCOPE_BASE_URL=http://127.0.0.1:8001   # 同进程内，跑在本机

# 模型
export AI_PROVIDER=minimax
export AI_MODEL=MiniMax-M3
export AI_API_KEY=***
```

> ⚠️ `AGENTSCOPE_BASE_URL` 是 **127.0.0.1:8001**（AgentScope app 和平台主服务同进程），
> 多副本时每个副本各自有一个 8001 —— 这是对的（它连自己的 PG/Redis）。
> 但**不能**让 A 副本的请求打到 B 副本的 8001，否则 session 会错位。

### 3.4 工作区共享的注意事项（NFS / NAS）

> 具体的挂法、权限、目录结构、三节点启动步骤见 **[§7.2 NAS 共享工作区](#72-nas-共享工作区)**。

- `AI_WORKSPACE` 下有 `skills/`（平台物化的 SKILL.md）、`tools.json`、`knowledge/`、
  `agents/<user>/`（每用户工作区）、`memory/<user>/`（ReMe）。
- **写入要原子** ✅ **已实现**：`workspace.py` / `cmdb/ai_runtime.py` 现在
  写文件用「临时文件 + `os.replace`」原子替换、目录不再 `rmtree` 重建、
  整段物化用 `flock` 跨实例互斥（锁文件 `workspace/.materialize.lock`），
  并保持原文件权限（`mkstemp` 默认 0600，不保持的话多用户互相读不到）。
  实测：多副本共用 NAS 时不再出现「读到半截 tools.json / 技能目录扑空」。
- NFS 的 `noatime`、root_squash、跨机 uid/gid 一致性要提前验证；
  ReMe 记忆目录会频繁写小文件，建议单独挂一个卷。

---

## 4. 对外暴露面：网关统一认证 + 后端收口

用户问过："AI 底座运行时不是不对外吗，网关统一认证干嘛？" —— 这里把边界说清楚：

| 东西 | 走不走网关 | 为什么 |
|---|---|---|
| 浏览器 → `/api/ai-base/*`（对话、范围、工具、workspace） | ✅ 走 | **这是对外接口**，聊天接口裸奔等于 anyone 都能用模型额度。必须有统一认证 |
| 浏览器 → `/api/ai/*`（Skill/MCP/授权/飞书） | ✅ 走 | 同上，是管理面接口 |
| AgentScope app `:8001`（框架 REST：/agent /sessions /hub …） | ❌ **不走** | 内部运行时，只绑 `127.0.0.1`；官方 WebUI 直连它 |
| CMDB MCP `:9071` | ❌ **不走** | 只给平台内部（AI 底座消费 MCP 工具） |
| 平台 → auth-all / CMDB 的内部调用 | ❌ 不走 | 服务间调用 |

> 🔴 **但现在有个洞**：`:9073` / `:9070` / `:9060` 都监听 `0.0.0.0`，
> 局域网内**可以直接连端口绕过网关**（网关的统一认证就形同虚设）。
> 生产必须收口，二选一：
> 1. **防火墙/安全组**：只允许网关所在网段访问这些端口（APISIX 容器走 host.docker.internal，
>    要放行 docker 网桥段 `172.16.0.0/12`）；
> 2. **把后端也放进 compose 私有网络**，只在内部暴露，nginx/网关是唯一入口。
>
> 这条也是「网关统一认证」真正生效的前提。

---

## 5. 部署步骤（生产形态）

```bash
# 1) 共享存储：把 AI_WORKSPACE 挂到 NFS（多副本共用）
#    例：192.168.32.130:/export/ai-workspace → /mnt/nfs/ai-workspace

# 2) 每个实例的环境变量（见 3.3），AI_WORKSPACE / AI_MEMORY_DIR 指到共享存储

# 3) 起 Nacos（配置中心 + 注册中心）→ 发布 AI 平台配置
python3 scripts/nacos/publish_config.py

# 4) 起 PG / Redis / ES 等中间件（高可用形态）

# 5) 起 AI 平台副本（每台机器一个进程）
bash scripts_dir/start-cp-ai-platform.sh

# 6) 起网关（多副本 APISIX + etcd），路由的 upstream 切 Nacos 发现
bash scripts_dir/start-cpo-api-gateway.sh

# 7) nginx：静态资源 + /api /auth 反代到网关（不直连后端）

# 8) 验证（见第 6 节）
```

> ⚠️ 上面是**单机**步骤。**生产多实例（NAS 共享工作区、三节点 10.128.251.39-41 等）
> 请直接照 [§7 生产多实例部署](#7-生产多实例部署三节点示例1012825139--40--41)** 做，
> 那里有共享层划分、NAS 挂法与权限、网关与 etcd 的多副本处理、逐步启动顺序和多实例验证。

---

## 6. 验证清单

```bash
# ① 注册：两个副本都要在 Nacos 里
curl 'http://<nacos>:8848/nacos/v1/ns/instance/list?serviceName=cps-ai-platform&groupName=DEFAULT_GROUP&namespaceId=st-observable'

# ② 统一认证：没 token 必须 401（网关挡）
curl -i http://<gateway>:9000/api/ai-base/capabilities

# ③ 多用户隔离：两个账号的 scope 必须不同
TOKEN_A=$(登录 admin); TOKEN_B=$(登录 E0028517)
curl -s http://<gateway>:9000/api/ai-base/scope -H "Token: $TOKEN_A" -H 'X-User-ID: 1'
curl -s http://<gateway>:9000/api/ai-base/scope -H "Token: $TOKEN_B" -H 'X-User-ID: 7'

# ④ 记忆隔离：两个用户的记忆目录必须不同
ls $AI_MEMORY_DIR            # 应能看到 <admin> 和 <E0028517> 两个目录

# ⑤ 切副本重试：停掉一个实例，请求应仍然成功（去掉该实例）
kubectl drain ...  # 或直接 kill 一个副本
curl -s http://<gateway>:9000/api/ai-base/capabilities -H "Token: $TOKEN_A"

# ⑥ 文件共享：在一个副本上写，另一个副本要能读到
touch $AI_WORKSPACE/.probe && ls $AI_WORKSPACE/.probe
```

---

## 7. 生产多实例部署（三节点示例：10.128.251.39 / .40 / .41）

> §3 是**方案**，这一节是**照着做就能起来的 runbook**。
> 三台机器假设：同版本代码、同规格、同一网段、都能访问共享层和 NAS。

### 7.1 角色划分：哪些是「共享一份」，哪些是「每台都起」

| 层 | 组件 | 份数 | 说明 |
|---|---|---|---|
| **共享** | PostgreSQL（`cmdb_ai` + `aiops_resource`） | 1 套 | 主备；连接串用 VIP/域名，**不能写死 IP** |
| **共享** | Redis | 1 套 | 消息总线 + 登出黑名单 + 缓存；哨兵/集群 |
| **共享** | Nacos | 1 套 | 配置中心 + 注册中心；三个副本都注册进去 |
| **共享** | Elasticsearch | 1 套 | 知识库向量库 |
| **共享** | **NAS（工作区）** | 1 份 | 见 §7.2 |
| **共享** | **etcd** | 1 套 | **APISIX 的路由存储 —— 多副本 APISIX 必须共用同一个**（见 §7.4） |
| 每台 | APISIX `:9000` | 3 | 共用上面那个 etcd → 三台路由完全一致 |
| 每台 | nginx `:80` | 3 | 静态资源 + `/api` `/auth` → **本机** APISIX |
| 每台 | auth-all `:9004` | 3 | 三台的 `AUTH_JWT_SECRET` 必须**一模一样** |
| 每台 | cps-cmdb-service `:9070` | 3 | 注册到 Nacos |
| 每台 | cps-ai-platform `:9073` | 3 | 内含 AgentScope app `:8001`（**只绑 127.0.0.1**） |
| 每台 | 人效服务 `:9060`（可选） | 3 | 同上 |

```
   10.128.251.39            10.128.251.40            10.128.251.41
   ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
   │ nginx :80    │         │ nginx :80    │         │ nginx :80    │
   │ APISIX :9000 │         │ APISIX :9000 │         │ APISIX :9000 │──┐
   │ auth-all:9004│         │ auth-all:9004│         │ auth-all:9004│  │ 共用
   │ cmdb   :9070 │         │ cmdb   :9070 │         │ cmdb   :9070 │  │ 同一个
   │ ai-plat:9073 │         │ ai-plat:9073 │         │ ai-plat:9073 │  │  etcd
   │  └ :8001     │         │  └ :8001     │         │  └ :8001     │  │
   └──────┬───────┘         └──────┬───────┘         └──────┬───────┘  │
          └────────────────────────┴────────────────────────┴──────────┘
                                   │
              ┌────────────────────┴────────────────────┐
              │ 共享： PG · Redis · Nacos · ES · etcd · NAS │
              └──────────────────────────────────────────┘
```

**流量怎么进**：nginx 每台都完整（静态资源 + 网关），所以 VIP/LB 挂哪台都行；
nginx → **本机** APISIX → APISIX 按 Nacos 里的实例列表轮询 → 三台后端。

**会话要不要粘滞**：**不需要**。AgentScope 的运行时实体（会话/消息/凭据）存在 **PostgreSQL**
（`AsyncSQLAlchemyStorage`），消息总线走 **Redis**，都��共享的 → 任何一台都能处理任何会话。
只有**一次正在进行的 SSE 流式响应**会固定在接住它的那台上（连接不断就没事）。

### 7.2 NAS 共享工作区

工作区根目录由环境变量 `AI_WORKSPACE` 指定，Nacos 配置里是 `${AI_WORKSPACE:}`，
所以**三台挂到同一个 NAS 路径**即可。

#### 挂载（NFS 与 SMB/CIFS 两种常见形态）

```bash
# —— NFS（Linux NAS / 存储设备）——
mkdir -p /mnt/nas/ai-workspace
mount -t nfs -o rw,noatime,soft,intr,nfsvers=4       10.128.251.39:/export/ai-workspace /mnt/nas/ai-workspace

# —— SMB/CIFS（Windows 共享 / 群晖等 NAS 的 SMB）——
mount -t cifs //nas-host/ai-workspace /mnt/nas/ai-workspace \
      -o username=xxx,password=xxx,vers=3.0,cache=none

# 写进 /etc/fstab，重启自动挂
# 10.128.251.39:/export/ai-workspace /mnt/nas/ai-workspace nfs rw,noatime,soft,_netdev 0 0
```

> `soft` 而不是 `hard`：NAS 抖动时 `hard` 会让进程卡死在不可中断睡眠（`D` 状态），
> 服务假死、nginx 超时但进程还在；`soft` 会返回错误，程序可以重试。
> `noatime` 能显著减少小文件写放大（ReMe 记忆目录写得很碎）。

#### 权限（最容易踩的一条）

服务是以**非 root** 用户跑的，NAS 上的目录属主必须对得上：

```bash
# 三台用同一个 uid/gid 起服务最省事（否则 NAS 上要 chown 出一堆用户）
groupadd -g 2000 star && useradd -u 2000 -g 2000 -M -s /sbin/nologin star
chown -R 2000:2000 /mnt/nas/ai-workspace
```

- **root_squash**：NAS 默认把 root 映射成 nobody → root 写的文件别人读不了。
  物化出来的 `SKILL.md` / `tools.json` 必须让**运行服务的那个用户**能读。
- 跨机器写入时，**所有节点上的服务用户 uid/gid 必须一致**（否则 A 写的文件 B 读不了）。

#### 目录结构（谁写、谁读）

| 路径 | 谁写 | 内容 |
|---|---|---|
| `skills/<code>/` | ai-platform、cmdb-service（物化） | `SKILL.md` + `scripts/ references/ assets/`（能力包解包） |
| `tools.json` | 同上 | MCP Server 列表 |
| `knowledge/KNOWLEDGE.md` | 同上 | 领域知识（资源类型/关系类型） |
| `packages/skill-<code>.zip` | 管理台导入 | 能力包原件（物化时解包） |
| `agents/<user>/` | 运行时 | 每用户工作区 |
| `memory/<user>/` | ReMe 中间件 | 长期记忆（**小文件高频写**） |

#### 三个必须知道的坑

1. **物化是「重建」操作，多实例并发会写坏文件** ——
   `skills/<code>/` 会被重建、`tools.json` 会被覆盖写。
   两个实例同时物化 → 另一个实例正好读到半截 JSON → **MCP 工具加载失败，Agent 报错**。
   ✅ **已修**：`workspace.py` / `cmdb/ai_runtime.py` 现在
   - 写文件一律「临时文件 + `os.replace`」**原子替换**（POSIX/NFS 都原子）；
   - 目录**不再 `rmtree` 重建**（重建期间别的实例正好去读会扑空），改成原地同步文件；
   - 整段物化在 **`flock` 锁**里跑（锁文件 `workspace/.materialize.lock`），跨实例互斥；
   - 文件权限**保持原样**（`mkstemp` 默认 0600，不保持的话多用户互相读不到）。
2. **记忆目录单独挂**：`memory/<user>/` 是小文件高频写，NAS 的小文件 IO 很弱，
   和 skills 混在一起会拖慢整个工作区。建议单独一个挂载点或本地 SSD + 定期同步。
3. **NAS 只放工作区**，别把 **PG 数据目录**放 NAS（锁和 fsync 语义不对，会损坏数据库）。

#### 挂载验证（三台都要跑）

```bash
mountpoint /mnt/nas/ai-workspace                 # 已挂载
touch /mnt/nas/ai-workspace/.probe && rm /mnt/nas/ai-workspace/.probe   # 可写
# 跨机可见性：在 39 上写，40 上读
echo hi > /mnt/nas/ai-workspace/.probe && ssh 10.128.251.40 cat /mnt/nas/ai-workspace/.probe
```

### 7.3 每台机器统一的环境变量

写成 `/etc/profile.d/star-devops.sh`（三台**内容必须完全一致**）：

```bash
# ---- 共享存储：NAS ----
export AI_WORKSPACE=/mnt/nas/ai-workspace
export AI_MEMORY_DIR=$AI_WORKSPACE/memory

# ---- 共享中间件：都用 VIP / 域名，别写死某一台 ----
export AI_DB_HOST=<PG-VIP>
export AI_DB_NAME=cmdb_ai
export AI_DB_USER=***
export AI_DB_PASSWORD=***
export REDIS_HOST=<Redis-VIP>
export REDIS_PASSWORD=***
export NACOS_SERVER_ADDR=<Nacos-VIP>:8848
export NACOS_NAMESPACE=st-observable
export NACOS_CONFIG_ENABLED=true

# ---- 密钥：三台必须一致 ----
# 网关与 auth-all 同一把，否则网关验签失败，所有请求 401
export AUTH_JWT_SECRET=<同一把，>=64字节>
export AI_API_KEY=***

# ---- 运行时依赖 ----
export AUTH_BASE_URL=http://<本机>:9004      # 或直接指向 auth-all 的 VIP
export CMDB_BASE_URL=http://<本机>:9070
# ⚠️ AgentScope app 和平台主服务同进程，**必须指本机**：
#    指到别的副本会导致 session 错位（用户 A 的会话在 B 副本上找不到）
export AGENTSCOPE_BASE_URL=http://127.0.0.1:8001
```

> `AUTH_JWT_SECRET` 与 `AI_API_KEY` 三台必须一致；
> `AI_WORKSPACE` 三台必须指向**同一份**（否则各自的技能/工具不一样，用户在不同节点上看到的能力会飘）。

### 7.4 网关与 etcd（多副本最容易错的地方）

**当前 compose 是单机方案**：etcd 是 compose 里的一个服务，用的是 named volume `etcd-data`，
`apisix.yaml` 里写死 `deployment.etcd.host: ["http://etcd:2379"]`。

多节点要改成：

1. **只在一处跑 etcd**（建议单独一台，或放在 39 上），并把 2379 暴露给另外两台：
   ```yaml
   etcd:
     ports:
       - "2379:2379"      # 多副本 APISIX 要连它
   ```
2. **三台的 `apisix.yaml` 都改成同一个地址**：
   ```yaml
   deployment:
     etcd:
       host:
         - "http://10.128.251.39:2379"    # 共享 etcd 的地址
   ```
   ⚠️ 3.11 的 etcd 段必须挂在 `deployment` 下面；写顶层 `etcd:` 会静默退回 `127.0.0.1:2379`，
   容器起不来报 "all etcd nodes are unavailable"。
3. **路由只 bootstrap 一次**：路由写进**共享的 etcd**，三台 APISIX 都能看到。
   ```bash
   # 在装了 apisix.yaml 的任意一台执行（Admin API 绑在 127.0.0.1:9180，只对本机开放）
   bash cps-api-gateway/apisix/init_apisix_route.sh
   ```
4. **别在三台各跑一个 etcd** —— 那三份路由数据会分裂，行为随机（这个坑很难查）。

### 7.5 启动顺序（每台都按这个顺序）

```bash
# ① 共享层先起（只需在一处确认它们活着）
#    PG / Redis / Nacos / ES / etcd —— 三台都依赖它们
#    Nacos 检查：
curl -s "http://<Nacos-VIP>:8848/nacos/v1/ns/service/list?pageNo=1&pageSize=10&namespaceId=st-observable"

# ② 挂 NAS（先挂再起服务，否则物化会写到本地目录）
mountpoint /mnt/nas/ai-workspace || mount /mnt/nas/ai-workspace

# ③ auth-all（网关要验它的 token）
bash scripts_dir/start-auth-all.sh

# ④ CMDB 资源域
bash scripts_dir/start-cp-cmdb-service.sh

# ⑤ AI 平台（含 AgentScope app :8001）
bash scripts_dir/start-cp-ai-platform.sh

# ⑥ 网关：etcd → APISIX（多副本共用同一个 etcd，见 §7.4）
cd cps-api-gateway/apisix && docker compose up -d etcd apisix
# 路由只推一次（推到共享 etcd）
bash cps-api-gateway/apisix/init_apisix_route.sh

# ⑦ nginx（静态资源 + /api /auth → 本机 APISIX）
systemctl restart nginx

# ⑧ 健康检查（每台都跑）
curl -fsS http://127.0.0.1:9073/healthz && echo " ai-platform ok"
curl -fsS http://127.0.0.1:9070/healthz && echo " cmdb ok"
curl -fsS http://127.0.0.1:9000/apisix/admin/routes -H "X-API-KEY: $(grep -m1 '^APISIX_ADMIN_KEY=' cps-api-gateway/apisix/.env | cut -d= -f2)" >/dev/null && echo " gateway ok"
```

### 7.6 多实例特有的验证

```bash
# ① 三个副本都要在 Nacos 里（网关按这个列表转发）
curl -s "http://<Nacos-VIP>:8848/nacos/v1/ns/instance/list?serviceName=cps-ai-platform&groupName=DEFAULT_GROUP&namespaceId=st-observable" \
  | python3 -c "import json,sys; h=json.load(sys.stdin)['hosts']; print('实例数', len(h)); [print(' ', i['ip']+':'+str(i['port'])) for i in h]"

# ② 三个实例的工作区必须是同一份
for ip in 10.128.251.39 10.128.251.40 10.128.251.41; do
  echo -n "$ip: "; ssh $ip "md5sum /mnt/nas/ai-workspace/tools.json 2>/dev/null | cut -c1-32"
done
#   → 三个 md5 必须一样

# ③ 停掉一台，流量要自动切走（网关按 Nacos 实例列表，不粘滞）
ssh 10.128.251.41 "bash scripts_dir/stop-cp-ai-platform.sh"
curl -s -o /dev/null -w "%{http_code}\n" http://<LB-VIP>/api/ai-base/capabilities   # 仍然要 200
ssh 10.128.251.41 "bash scripts_dir/start-cp-ai-platform.sh"

# ④ 跨实例一致性：同一账号在两台上看到的技能/工具必须一样
curl -s http://10.128.251.39/api/ai-base/scope -H "Token: $TOKEN" > /tmp/scope39.json
curl -s http://10.128.251.40/api/ai-base/scope -H "Token: $TOKEN" > /tmp/scope40.json
diff /tmp/scope39.json /tmp/scope40.json && echo "scope 一致"

# ⑤ 三个副本的 JWT_SECRET 必须一致（网关验签）
for ip in 10.128.251.39 10.128.251.40 10.128.251.41; do
  echo -n "$ip "; ssh $ip "grep -c . /dev/null; md5sum <(echo \$AUTH_JWT_SECRET)" 2>/dev/null || true
done
```

### 7.7 滚动更新与回滚

- **配置变更**：改 **Nacos**（`refresh-enabled: true` → 热生效，不用重启）。
  ⚠️ 环境变量类改动（`AI_WORKSPACE` / `AUTH_JWT_SECRET`）**不在 Nacos 里**，要改环境变量并重启。
- **代码更新**：逐台滚动（`bash scripts_dir/stop-*.sh && bash scripts_dir/start-*.sh`），
  一次一台；滚动期间该台的流量由 Nacos 自动摘除（实例摘除有延迟，几十秒）。
- **回滚**：代码用 git 回退后重新滚动；配置在 Nacos 里改回再发布。
- **不要三台同时重启** —— 会同时失去全部后端。

---

## 8. 风险与回滚

| 风险 | 表现 | 处置 |
|---|---|---|
| 工作区没共享 | 副本 A 装好的技能，副本 B 看不到；ReMe 记忆"时有时无" | 挂 NFS；没挂就别开多副本 |
| 会话串号 | A 看到 B 的会话 | 上线前补 session 的 user_id 校验（第 2 节缺口 1） |
| 网关被绕过 | 直接打 :9073 免认证 | 防火墙收口（第 4 节） |
| 模型凭据没同步 | 某副本起不来或对话报"无凭据" | 凭据在 PG，启动时 `model_setup.ensure_agent_model()` 会补齐；确认副本都能写 PG |
| 端口/SSE 代理丢缓冲 | 对话一个字一个字蹦或超时 | nginx 对 `/api/ai-base/chat` 关 `proxy_buffering`、读超时 300s |

**回滚**：多副本是「加机器」，回滚 = 把网关 upstream 切回单实例（或摘掉副本），
数据都在 PG/Redis/共享存储里，不丢。
