# APISIX 网关部署（star-devops）

> 目标：用 **APISIX 3.11 + etcd** 替换原来的 KrakenD 网关，在网关层做**统一认证**，
> 并把路由改成**声明式**（仓库里的 json 是唯一事实来源）。
> 统一鉴权的方案说明见 `docs/apisix_auth统一鉴权设置.md`。

---

## 1. 组件与端口

| 组件 | 端口 | 说明 |
|---|---|---|
| APISIX | `9000` | 业务流量，nginx 的 upstream 指向它 |
| APISIX Admin API | `127.0.0.1:9180` | 改路由用，**只绑本机回环** |
| APISIX Dashboard | `127.0.0.1:9090` | 可视化查看路由（`admin` / `admin`） |
| etcd | 容器内 `2379` | APISIX 的配置存储（`deployment.etcd.host`） |
| Nacos | `8848` / `9848` / `8090` | 配置中心 + 注册中心（**APISIX 目前不用它做服务发现**） |
| Redis | `6379` | 登出黑名单（`logoutToken_<token>`） |

上游服务都跑在宿主机上，compose 里通过 `extra_hosts: host.docker.internal:host-gateway` 解析。

## 2. 目录结构

```
cps-api-gateway/apisix/
├── apisix.yaml            # 覆盖镜像内置 conf/config.yaml（挂载为 :ro）
├── docker-compose.yml     # etcd + apisix + dashboard
├── .env                   # 密钥的唯一事实源（JWT 密钥 + Admin Key）
├── bootstrap-routes.sh    # 把 routes/*.json 推到 Admin API（幂等）
├── init_apisix_route.sh   # 一键初始化：下发路由 + 统一认证链路探活
├── dashboard/
│   └── conf.yaml          # Dashboard 配置（etcd 地址、登录账号）
├── plugins/
│   └── cmdb-auth.lua      # 自研统一认证插件
└── routes/                # 声明式路由（唯一事实来源）
    ├── auth-all.json      # /auth/*        → auth-all:9004
    ├── cmdb.json          # /api/cmdb/*    → cps-cmdb-service:9070
    ├── ai-base.json       # /api/ai-base/* → cps-ai-base-service:9073
    ├── ai-admin.json      # /api/ai/*      → cps-ai-base-service:9073
    ├── ai-productivity.json
    └── astrbot.json
```

## 3. 启停

```bash
# 启动（docker compose up + 下发路由 + 探活）
bash scripts_dir/start-cpo-api-gateway.sh

# 停止
bash scripts_dir/stop-cpo-api-gateway.sh

# 完整初始化（改过 routes/*.json 或插件后跑这个）
bash cps-api-gateway/apisix/init_apisix_route.sh
```

`init_apisix_route.sh` 的探活项：

```
/auth/login（免登录，携带正确账号）-> 200
/api/cmdb/ci?typeCode=APP（无 token）-> 401 Missing token
/api/cmdb/ci?typeCode=APP（假 token）-> 401 Invalid or expired token
/api/cmdb/ci?typeCode=APP（真 token）-> 200
注销后复用同一 token            -> 401 Token revoked
```

> 探活会真的调一次 `/auth/logout`（注销一个刚登录出来的会话），无副作用。
> 探活用的账号口令可以用 `ADMIN_ACCOUNT` / `ADMIN_PASSWORD` 覆盖。

---

## 4. apisix.yaml（3.11 的坑都在这）

### 4.1 etcd 必须挂在 `deployment` 下面

```yaml
deployment:
  role: traditional
  role_traditional:
    config_provider: etcd
  etcd:
    host:
      - "http://etcd:2379"     # 必须带 scheme
    prefix: "/apisix"
```

> 顶层 `etcd:` 是 3.13 才有的写法，**3.11 不认**。写错的话 etcd 地址会静默退回
> `127.0.0.1:2379`，容器起不来，报 `all etcd nodes are unavailable`。

### 4.2 顶层 `plugins:` 是白名单，不是追加项

```yaml
plugins:
  - real-ip
  - ...            # 镜像默认列表要**整个抄下来**
  - cmdb-auth      # 自研插件加在最后
```

> APISIX 3.11 启动时按这个数组挨个 `require` 插件（`apisix/plugin.lua` 的 `load()`），
> 数组里没有的插件**不会被加载**；而配置文件一旦写了 `plugins`，就会**整段覆盖**
> 镜像默认值（`apisix/cli/file.lua` 的 `merge_conf` 对数组是直接赋值）。
> 只写 `plugins: [cmdb-auth]` 的后果：`limit-count` / `cors` / `proxy-rewrite` 全被卸掉，
> 下发路由时报 `unknown plugin [limit-count]`。
>
> 升级镜像后重新生成这一段：
> ```bash
> docker exec cpo-api-gateway \
>   awk '/^  plugins = \{/,/^  \},/' /usr/local/apisix/apisix/cli/config.lua
> ```

### 4.3 自定义 Lua 插件：路径 + lua 搜索路径 + 环境变量

```yaml
apisix:
  node_listen: 9000
  extra_lua_path: "/usr/local/openresty/lualib/?.lua;;"

nginx_config:
  envs:
    - AUTH_JWT_SECRET
```

- **插件文件位置**：Admin API 是 `require("apisix.plugins.<name>")` 找插件，
  所以文件必须**直接**放在 `/usr/local/apisix/apisix/plugins/<name>.lua`。
  compose 里是 `./plugins/cmdb-auth.lua:/usr/local/apisix/apisix/plugins/cmdb-auth.lua:ro`，
  放子目录（如 `plugins/custom/`）会报 `unknown plugin [cmdb-auth]`。
- **`resty.redis`** 在 `/usr/local/openresty/lualib/resty/redis.lua`，
  镜像默认 `lua_package_path` 只有 `$prefix/deps/share/lua/5.1`，找不到它 →
  必须加 `extra_lua_path`。（`resty.jwt` 在默认路径里，不用加。）
- **环境变量**：nginx 默认只把白名单里的变量透传给 worker（默认只有 `TZ`），
  不在 `nginx_config.envs` 里声明的话，插件里 `os.getenv("AUTH_JWT_SECRET")` 是 nil，
  所有请求返回 500 `Auth secret not configured`。

### 4.4 Admin API 安全

```yaml
deployment:
  admin:
    admin_listen: { listen: 0.0.0.0, port: 9180 }
    allow_admin: [127.0.0.1/24, 172.16.0.0/12, 192.168.0.0/16]
    admin_key_required: true
    admin_key:
      - name: admin
        key: "${{APISIX_ADMIN_KEY:=edd1c9f034335f136f87ad84b625c8f1}}"
        role: admin
```

- `allow_admin` 必须放行 docker 网桥段（`172.16.0.0/12`），否则宿主机经 `127.0.0.1:9180`
  访问会被判成非法来源直接 403。
- Admin API 端口在 compose 里绑的是 `127.0.0.1:9180`，**不要**暴露到公网。

---

## 5. 统一认证插件 cmdb-auth

### 5.1 密钥必须两端一致

**唯一事实源**：`cps-api-gateway/apisix/.env`

```
AUTH_JWT_SECRET=<HS512 密钥，>= 64 字节>
APISIX_ADMIN_KEY=<Admin API 密钥>
```

- `.env` **不入库**（在 `.gitignore` 里），仓库里只有 `.env.example`。
  换机器/新克隆时：`cp cps-api-gateway/apisix/.env.example cps-api-gateway/apisix/.env` 再改密钥。
- compose 里写的是 `${AUTH_JWT_SECRET:?请在 cps-api-gateway/apisix/.env 里设置 AUTH_JWT_SECRET}`，
  没配就直接报错退出（不会静默用一个错的密钥）。

| 端 | 从哪拿 |
|---|---|
| auth-all | `scripts_dir/start-auth-all.sh` 读同一个 `.env`（或环境变量覆盖），再以 `-Dauth.jwt.secret=` 传给 JVM |
| APISIX | `docker compose` 自动读同目录的 `.env` 做插值 → 容器环境变量 `AUTH_JWT_SECRET`；再由 `nginx_config.envs` 透传给 worker |

> 🔴 **两边不一致 = 全站 401**：网关本地验签失败，所有带 token 的请求都返回
> `401 Invalid or expired token`。这个现象很容易被误判成「前端没带 token」。
> `init_apisix_route.sh` 现在会**先比对两边密钥**再下发路由，不一致直接报错退出。
>
> 另外注意：`.env` 里的值**不要**再抄到别的文件里 —— 本项目就因为 compose 里多抄了一份、
> 差了一个字符，导致网关和 auth-all 用了两把不同的密钥。
>
> 生产从密钥管理/环境变量下发，**不要写进仓库**。

### 5.2 路由里怎么挂

```json
"cmdb-auth": {
  "redis_host": "host.docker.internal",
  "redis_port": 6379,
  "redis_password": "zemarli_549",
  "skip_paths": "/auth/login|/auth/loginMode|/auth/loginInfo|/auth/captcha|/auth/refreshToken"
}
```

- `skip_paths` 是「**`|` 分隔的路径清单**」，不是正则：
  - 精确匹配：`/auth/login`
  - 前缀匹配：`/auth/public/*`
  - ⚠️ Lua 的模式串**不支持 `|` 分支**，写成 `"^/auth/(login|captcha)$"` 永远匹配不上。
- `/auth/refreshToken` 必须在白名单里：它是用 body 里的 `refresh_token` 换新 token，
  请求头上没有有效的 access token。
- `/auth/logout` **不要**放进白名单：注销要先验签，再把 token 写进 Redis 黑名单。

### 5.3 身份注入

```lua
ngx.req.clear_header("X-User-Id")   -- 先清掉客户端可能伪造的
core.request.set_header(ctx, "X-User-Id", tostring(payload.userId))
core.request.set_header(ctx, "X-Account", tostring(payload.account))
```

> `core.request.set_header(ctx, name, nil)` 会报错，**删请求头要用 `ngx.req.clear_header`**。

---

## 6. 路由下发

- 路由**不在** `apisix.yaml` 里，而是 `routes/*.json`，由 `bootstrap-routes.sh` 通过
  Admin API `PUT /apisix/admin/routes/<id>` 下发到 etcd（幂等，推送前先 DELETE 同 id 旧路由）。
- 改路由的流程：**改 json → 跑 `init_apisix_route.sh`**。
- 脚本会先做本地校验（Admin API 不认识的字段会直接 400，先自己拦一道）。

新增一条路由：

```json
{
  "id": "my-service",
  "uri": "/api/my-service/*",
  "methods": ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"],
  "upstream": {
    "type": "roundrobin",
    "scheme": "http",
    "pass_host": "rewrite",
    "nodes": { "host.docker.internal:9080": 1 },
    "upstream_host": "host.docker.internal"
  },
  "plugins": {
    "cmdb-auth": {
      "redis_host": "host.docker.internal",
      "redis_port": 6379,
      "redis_password": "zemarli_549"
    }
  }
}
```

### 6.1 上游节点来自 Nacos（服务发现）

APISIX 3.11 **自带** nacos discovery（`apisix/discovery/nacos`，走 Nacos v1 OpenAPI），
不用自编译带 `nacos-nginx-module` 的 nginx。

```yaml
# apisix.yaml
discovery:
  nacos:
    host:
      - "http://host.docker.internal:8848"   # 容器里不能用 127.0.0.1
    prefix: "/nacos/v1/"
    timeout: { connect: 2000, send: 2000, read: 5000 }
```

```json
// routes/cmdb.json
"upstream": {
  "discovery_type": "nacos",
  "service_name": "cps-cmdb-service",
  "discovery_args": { "namespace_id": "st-observable", "group_name": "DEFAULT_GROUP" },
  "type": "roundrobin", "scheme": "http",
  "pass_host": "rewrite", "upstream_host": "host.docker.internal"
}
```

要点：

- `nodes` 与 `service_name + discovery_type` **二选一**（schema 是 oneOf）。
- **服务必须真的注册到 Nacos**，且注册 IP 是别的进程访问得到的地址
  （本项目注册 `192.168.32.128`；注册 `127.0.0.1` 等于白注册）。
- discovery 的实例列表是**定时拉取**的（默认 30s），改完路由后第一次可能 503，
  等一轮或重启网关即可；`init_apisix_route.sh` 的探活能立刻看出问题。
- 没注册到 Nacos 的服务（比如 AstrBot）保持静态 `nodes`。

服务名对照：`auth` / `cps-cmdb-service` / `cps-ai-platform` / `cps-ai-productivity-service`，
注册组统一 `DEFAULT_GROUP`，命名空间 `st-observable`。

---

## 7. nginx 对接

```nginx
upstream cps_api_gateway {
    server 127.0.0.1:9000;
    keepalive 32;
}

location /api/  { proxy_pass http://cps_api_gateway/api/;  ... }
location /auth/ { proxy_pass http://cps_api_gateway/auth/; ... }
```

配置在 `/etc/nginx/sites-available/star-devops`（**不在仓库里**，改完 `nginx -s reload`）。

---

## 8. 排错清单

| 症状 | 原因 | 处理 |
|---|---|---|
| `unknown plugin [cmdb-auth]` | 插件文件没放在 `/usr/local/apisix/apisix/plugins/` 下 | 改 compose 的挂载路径 |
| `unknown plugin [limit-count]` | 顶层 `plugins` 写了子集，覆盖掉了默认列表 | 把默认列表整个抄下来再加 `cmdb-auth` |
| 所有请求 500 `Auth secret not configured` | nginx 没把 `AUTH_JWT_SECRET` 透传给 worker | `nginx_config.envs` 加一项，重启容器 |
| 401 `Invalid or expired token`（登录正常但业务接口全 401） | 网关与 auth-all 的**密钥不一致** | 比对两端 `AUTH_JWT_SECRET`；两边都从 `cps-api-gateway/apisix/.env` 取 |
| 401 `Missing token`（明明带了 token） | 前端没带 `Token` 头 | 前端拦截器里注入 `Token` 头 |
| 401 `Token revoked` | token 被注销（Redis 黑名单） | 重新登录 |
| 白名单不生效 | `skip_paths` 写成了正则 | 改成 `|` 分隔的路径清单 |
| 所有 token 都被判「已注销」 | 没判 `ngx.null` | lua-resty-redis 取不到 key 时返回 `ngx.null` |
| 改了 `apisix.yaml` 没生效 | config.yaml 是容器启动时生成的，不是热加载 | `docker compose restart apisix` |
| 改了 `plugins/cmdb-auth.lua` 没生效 | Lua 模块被 require 缓存 | `docker compose restart apisix` |
| 改了 `.env` 里的密钥没生效 | 容器环境变量是创建时定下的 | `docker compose up -d`（重建容器）+ 重启 auth-all |

---

## 9. APISIX Dashboard（可视化）

| 项 | 值 |
|---|---|
| 地址 | http://127.0.0.1:9090/ （**只绑本机回环**） |
| 账号 | `admin` / `admin`（写在 `dashboard/conf.yaml` 的 `authentication.users`，**生产必须改**） |
| 容器 | `cpo-apisix-dashboard`，镜像 `apache/apisix-dashboard:latest`（3.0.1，360MB） |

要点：

- Dashboard **直连 etcd**（不是走 Admin API），配置里的 `etcd.endpoints` 要用 compose 网络名 `etcd:2379`。
- 它的 `allow_list` 要放行 docker 网桥段（`172.16.0.0/12`），否则宿主机访问会被拒。
- **只用来「看」**：本项目的路由事实源是仓库里的 `routes/*.json`，
  改路由请改 json 后跑 `init_apisix_route.sh`（Dashboard 3.0.1 的 schema 比 APISIX 3.11 老，
  在它里面改路由可能写出网关不认的配置）。
- 管理接口：`POST /apisix/admin/user/login` 换 token，然后带 `Authorization: <token>` 调
  `/apisix/admin/routes` 等。

```bash
# 单独起/停
cd cps-api-gateway/apisix && docker compose up -d dashboard
```

---

## 10. 与 Nacos 的关系

- 本项目的 Nacos 3.1.2 承担**配置中心 + 注册中心**（Spring Cloud Alibaba 用）。
- **APISIX 的 upstream 目前是静态写死的**，没接 Nacos 动态发现。
  要接的话需要自编译带 `nacos-nginx-module` 的 nginx 镜像，把 upstream 改成
  `http://<service-name>.<namespace>` 形式；当前服务数量少、端口固定，收益不大。
- Nacos 的部署文档见 `docs/Nacos3.1.2单机部署.md` / `docs/Nacos3.1.2三节点集群部署.md`。

---

## 11. 升级 APISIX 镜像的检查清单

1. `docker pull apache/apisix:<新版本>` 并改 compose 的 image tag；
2. 重新生成顶层 `plugins:` 列表（见 4.2 的 awk 命令），加上 `cmdb-auth`；
3. 检查 `apisix.yaml` 的 `deployment.etcd`（3.13 改成顶层 `etcd:`）；
4. `docker compose up -d && bash cps-api-gateway/apisix/init_apisix_route.sh`；
5. 看 `docker logs cpo-api-gateway | grep -i plugin` 确认 `cmdb-auth` 在加载列表里。
