# APISIX 统一鉴权方案（star-devops 落地版）

> 本文是**方案 + 落地实现**的说明，代码已在本仓库跑通（本地 :9000 网关 + :80 nginx）。
> 涉及文件：
> - 插件：`cps-api-gateway/apisix/plugins/cmdb-auth.lua`
> - 网关配置：`cps-api-gateway/apisix/apisix.yaml`
> - 路由（含白名单）：`cps-api-gateway/apisix/routes/*.json`
> - 路由下发：`cps-api-gateway/apisix/init_apisix_route.sh`
> - 部署文档：`docs/APISIX网关部署.md`
> - 密钥共享：`auth-all/auth-service/.../util/JWTUtil.java`、`scripts_dir/start-auth-all.sh`

---

## 0. 一句话结论

**鉴权收口在 APISIX**：网关用自研 Lua 插件本地验签 + 查 Redis 注销黑名单，
把身份写成 `X-User-Id` / `X-Account` 头透传给下游；下游微服务**不再解析 JWT**，
只读这两个头做自己的数据范围（RBAC）判断。

为什么不用 `forward-auth`（转发到 auth-all 校验）：
`forward-auth` 每请求都要多一跳 HTTP（auth-all 是 Java 进程，有线程池调度），
本项目量级不大但**每个 AI 对话请求都要转发**（SSE 长连接更贵）；
本地验签是纯内存计算（~0.1ms），Redis 查询 ~0.5ms，比转发快一个数量级，
而且 auth-all 挂了不会拖垮所有业务接口。

---

## 1. 第一层：前端（qiankun 主应用 & 子应用）

| 约定 | 本项目现状 |
|---|---|
| 登录收口 | 只有 `cps-basic-app-front`（门户）有登录页，子应用（CMDB / AI 能力平台）**没有独立登录页** |
| Token 共享 | 同域 `localStorage.userinfo`，子应用直接读（`token` / `user_name` / `workspace_id`） |
| 请求头 | **本项目用 `Token` 头**（不是 `Authorization: Bearer`）；网关插件两个都认，优先 `Token` |
| 401 处理 | 子应用 axios 拦截器里 `sessionExpired()`：清 `localStorage.userinfo` → 跳 `/login`（`cps-cmdb-front/src/api.ts`、`cps-ai-platform-front/src/api/client.ts`） |
| 菜单/按钮权限 | 主应用拉全量菜单树控路由；子应用按 `module_type` 区分（`CMDB_QUERY` / `AI_CAPABILITY`），菜单不混 |

> ⚠️ **口令散列坑**：前端登录时先 `md5(明文)` 再发给后端，后端再散列一次。
> 库里同时存在 `md5(明文)` 和 `hmacMd5(md5(明文))` 两种格式，后端都兼容。
> 直接用 curl 传明文能登进去（因为 `md5(明文)` 恰好等于库里的值），**但浏览器登不进去**——
> 排查时别被这个骗了。详见 `docs/` 里的登录口令约定。

---

## 2. 第二层：网关层（APISIX）

### 2.1 现状：APISIX 3.11 + Nacos 3.1.2

- **Nacos 在本项目的角色是「配置中心 + 注册中心」**，服务之间的注册发现由 Spring Cloud Alibaba 用；
  **APISIX 的 upstream 目前是静态写死的**（`host.docker.internal:9004` 等），
  没有接 Nacos 动态发现。理由：APISIX 接 Nacos 发现要额外跑 `nacos-nginx-module`（需自编译 nginx），
  收益不大；后端服务数量不多、端口固定。
- 路由是**声明式**的：`routes/*.json` → `init_apisix_route.sh` 通过 Admin API PUT 到 etcd。

### 2.2 统一认证插件 `cmdb-auth`

处理流程（`rewrite` 阶段，路由匹配之后执行）：

1. **取 token**：`Token` 头优先，其次 `Authorization: Bearer <token>`；
2. **本地验签**：`resty.jwt` HS512，密钥来自 `AUTH_JWT_SECRET`（与 auth-all 同一把）；
3. **查注销黑名单**：Redis `GET logoutToken_<token>`（auth-all 注销时写入）；
4. **身份注入**：先 `ngx.req.clear_header` 掉客户端可能伪造的 `X-User-Id` / `X-Account`，
   再写 token 里解析出来的真实值。

关键实现约束（踩过的坑）：

| 坑 | 结论 |
|---|---|
| 插件文件放哪 | 必须**直接**放 `/usr/local/apisix/apisix/plugins/<name>.lua`；Admin API 是 `require("apisix.plugins.<name>")`，放子目录会报 `unknown plugin` |
| 顶层 `plugins:` | 是**白名单**不是追加项。写 `plugins: [cmdb-auth]` 会把 `limit-count`/`cors` 等全卸掉，下发路由时报 `unknown plugin [limit-count]`。正确做法：把镜像默认列表**整个抄下来**再加一行 |
| `resty.redis` 找不到 | 镜像默认 `lua_package_path` 只有 `$prefix/deps/share/lua/5.1`，要加 `apisix.extra_lua_path: "/usr/local/openresty/lualib/?.lua;;"`（`resty.jwt` 在默认路径里，不用加） |
| 环境变量读不到 | nginx 默认只透传白名单里的环境变量（默认只有 `TZ`），插件里 `os.getenv("AUTH_JWT_SECRET")` 会是 nil → 全部请求 500。解法：`nginx_config.envs: [AUTH_JWT_SECRET]` |
| 白名单不是正则 | Lua 模式串**不支持 `|` 分支**，`"^/auth/(login\|captcha)$"` 永远匹配不上。插件里 `skip_paths` 改成「`\|` 分隔的路径清单」，`/xxx/*` 结尾表示前缀匹配 |
| Redis key 不存在 | lua-resty-redis 返回的是 `ngx.null`（既不是 `nil` 也不是 `false`），不单独判掉会把所有 token 当成「已注销」 |
| 拿路径 | APISIX 3.11 的 `core.request` 没有 `get_path`，`ctx.var.path` 恒为 nil，要用 `ctx.var.uri` |

### 2.3 JWT 契约（auth-all 签发 / 网关校验）

```
header : {"alg":"HS512"}
payload: {"userId":"1","account":"admin","iat":...,"exp":...}   ← 注意没有 jti
```

- **没有 `jti`** → 黑名单只能按 **token 本身**做 key：`logoutToken_<token>`（TTL = accessToken 有效期）。
- 密钥：HS512 要求 **≥ 64 字节**，两边必须完全一致。
  - auth-all：`java -Dauth.jwt.secret=...`（`JWTUtil.resolveSecretKey()`：系统属性 → 环境变量 `AUTH_JWT_SECRET` → 兜底 `~/.auth-all/jwt.secret`）
  - APISIX：容器环境变量 `AUTH_JWT_SECRET` + `nginx_config.envs` 放行
  - **两端不一致时表现**：网关返回 401 `Invalid or expired token`（不是 500），容易误以为是前端没带 token。

### 2.4 白名单（免登录接口）

在 `routes/auth-all.json` 的 `cmdb-auth.skip_paths` 里：

```
/auth/login|/auth/loginMode|/auth/loginInfo|/auth/captcha|/auth/refreshToken
```

- `/auth/refreshToken` 必须在白名单里：刷新接口是用 body 里的 `refresh_token` 换新 token，
  请求头上并没有有效的 access token。
- `/auth/logout` **不在**白名单：注销要先把 token 写进 Redis 黑名单，得先验签通过。

### 2.5 Redis 挂掉时怎么办（fail-open）

Redis 不可用 → 插件**放行**（只打 warn 日志）。理由：认证网关不能因为缓存故障把所有人挡在门外。
真要严格就改成 fail-closed，但要评估 Redis 的可用性。

### 2.6 身份透传（防伪造）

```
客户端 → [X-User-Id: 99999] + [Token: <合法 token>]
网关    → 校验通过 → clear_header(X-User-Id) → set_header(X-User-Id, 1)   ← 伪造值被覆盖
```

已实测：伪造 `X-User-Id: 99999` / `X-Account: hacker`，上游收到的是 `X-User-Id: 1` / `X-Account: admin`。

---

## 3. 第三层：微服务层

- **信任网关**：微服务只读 `X-User-Id` / `X-Account`（或自己解析 `Token` 头拿账号，做数据范围判断）。
  当前实现：`cps-cmdb-service` 仍自己解析 `Token` 头算 scope（纵深防御），网关是第二道关。
- **细粒度权限（RBAC）**：本项目的角色/菜单/部门数据在 **PostgreSQL `aiops_resource`**，
  **不在 Nacos**。Nacos 只管配置与注册。
- 内部服务互调：走内网，透传同样的 `X-User-Id` / `X-Account`。

---

## 4. 整体链路

```
[qiankun 主/子应用]
      │  (1) Token: <jwt>
      ▼
[nginx :80] ──/auth/ /api/──> [APISIX :9000]
                                  ├─(2) 本地验签（HS512，~0.1ms）
                                  ├─(3) Redis GET logoutToken_<token>（~0.5ms）
                                  └─(4) 写 X-User-Id / X-Account（先清伪造值）
                                  ▼
                    [auth-all :9004] [CMDB :9070] [AI 底座 :9073] [人效 :9060] ...
```

### 已验证的用例

| 用例 | 期望 | 实测 |
|---|---|---|
| `POST /auth/login`（无 token） | 放行到 auth-all | ✅ 200 |
| `GET /api/cmdb/ci`（无 token） | 网关 401 | ✅ `{"code":401,"message":"Missing token"}` |
| `GET /api/cmdb/ci`（带合法 token） | 放行到 CMDB | ✅ 200 |
| `GET /api/cmdb/ci`（带伪造 token） | 网关 401 | ✅ `Invalid or expired token` |
| `POST /auth/logout` → 再用旧 token | 网关 401 | ✅ `Token revoked` |
| 客户端伪造 `X-User-Id` | 被网关覆盖 | ✅ 上游收到 token 里的真实 userId |

---

## 5. 常见坑点与最佳实践

| 痛点 | 做法 |
|---|---|
| 子应用跨域 | 同域部署（nginx 同端口分发静态资源），不存在跨域；所有 API 走 `/api/`、`/auth/` 前缀到网关 |
| Token 过期无感刷新 | 统一在 axios 拦截器里做；子应用不要各自为政，避免并发竞态 |
| 子应用独立调试 | 子应用独立运行时（`!window.__POWERED_BY_QIANKUN__`）保留本地 mock 登录 |
| 忘记同步密钥 | 网关 401 `Invalid or expired token`；先比对两端 `AUTH_JWT_SECRET` 的 md5 |
| 白名单写成正则 | Lua 不支持 `\|` 分支，改成 `\|` 分隔的清单 |

---

## 6. 后续演进（还没做的）

1. **RBAC 下沉到网关**：现在网关只做「认证 + 身份注入」，没做「授权」。
   要做的话可以用 `opa`/`authz-casbin` 插件，或在 `cmdb-auth` 里加一个「路径 → 所需权限」的表。
2. **接公司 SSO**：APISIX 自带 `openid-connect` / `cas-auth` / `oidc` 插件；
   本项目现在的 `cmdb-auth` 只认本平台自己签的 JWT。接 SSO 的做法是：
   SSO 登录后由 auth-all 用 SSO 的票据换成本平台 token，后续链路不变；
   或者让网关直接用 `openid-connect` 插件验 ID Token（此时要重写插件的身份解析部分）。
3. **接 Nacos 服务发现**：自编译带 `nacos-nginx-module` 的 nginx 镜像，把 upstream 改成
   `http://<service-name>.<namespace>` 形式；目前静态 upstream 够用。
4. **多租户**：如果将来要加 `X-Tenant-Id`，在 JWT payload 里加 `tenantId`，
   插件 `inject_headers` 里加一项即可（下游也要同步改成读这个头）。

---

## 7. 本地开发（前端 dev server 模拟网关）

子应用独立起 dev server 时，用 Vite proxy 直接把请求转给后端服务，
并注入身份头（本地不验签，图方便）：

```ts
export default defineConfig({
  server: {
    proxy: {
      '/api/cmdb': {
        target: 'http://localhost:9070',
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on('proxyReq', (proxyReq, req) => {
            const token = req.headers['token'];
            if (token) {
              try {
                // 本地开发只解 payload，不验签
                const payload = JSON.parse(
                  Buffer.from(String(token).split('.')[1], 'base64').toString()
                );
                proxyReq.setHeader('X-User-Id', payload.userId ?? '');
                proxyReq.setHeader('X-Account', payload.account ?? '');
              } catch (e) {
                console.warn('本地代理解析 JWT 失败', e);
              }
            }
          });
        }
      }
    }
  }
});
```

> 注意：本地 dev server 不经过网关时，**后端服务自己的鉴权逻辑仍然生效**。
> 比如 `cps-cmdb-service` 没有合法 `Token` 头会直接 401，
> 这时候要么本地也带上 token，要么临时放宽后端的 scope 检查。
