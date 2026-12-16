# api-gateway 说明

## 它是干嘛的

`api-gateway` 就是所有后端服务前面的统一入口。

前端、飞书采集插件、AstrBot 调用方不直接访问多个后端，而是统一访问网关，再由网关按路径转发到具体服务。

## 解决的问题

### 1. 统一入口

只暴露一个网关地址，例如：

```text
https://api.xintu.local
```

而不是让前端分别记住：

- `auth-all`
- `cps-ai-productivity-service`
- `AstrBot`
- 未来的 CMDB / Zabbix 聚合服务

### 2. 统一鉴权

登录 token、LDAP、SSO、本地账号、采集插件上报 token 都可以先经过网关校验。

### 3. 统一治理

网关最适合统一做：

- 超时
- 限流
- 熔断
- 重试
- 灰度
- 黑白名单
- 访问审计

### 4. 统一安全

跨域、Header 白名单、下载鉴权、插件签名校验、IP 限制都可以集中做。

## 当前项目里的建议路由

- `/auth/**` -> `auth-all`
- `/api/productivity/**` -> `cps-ai-productivity-service`
- `/api/astrbot/**` -> `AstrBot`

## 当前选型

- 产品：`Apache APISIX`
- 当前版本口径：`3.13`（data_plane + etcd）
- 运行方式：`docker compose`（`cps-api-gateway/apisix/docker-compose.yml`）
- 配置方式：声明式路由文件 `cps-api-gateway/apisix/routes/*.json`，通过 Admin API 下发

> 旧实现 `KrakenD CE 2.13` 已归档在 `cps-api-gateway/legacy-krakend/`，仅供紧急回滚。

项目目录：

```text
cps-api-gateway/
├── apisix/
│   ├── apisix.yaml            # 基础配置（etcd、监听端口 9000、Admin API 9180）
│   ├── docker-compose.yml     # etcd + apisix
│   ├── bootstrap-routes.sh    # 路由下发（幂等）
│   └── routes/*.json          # 声明式路由（唯一事实来源）
└── legacy-krakend/
```

当前已经接入：

- 路由转发（按上游前缀收敛为 4 条通配路由）
- 前缀级限流（`limit-count`，按客户端 IP）
- 并发连接限制（`limit-req`）
- 上游超时（`upstream.timeout`）
- SSE 流式透传（`proxy-buffering: off`）
- Docker 化部署（etcd + apisix）
- 路由配置本地校验脚本
- 运行时改路由（Admin API PUT，按 route id 幂等）

## 当前技术选型

- 网关：`Apache APISIX`
- AI 人效后端：`Python 3 + Tornado`
- 飞书采集插件：`Go`

这样分工的原因：

- 网关更看重并发、连接转发和稳定性，适合直接用成熟的开源网关。
- 业务聚合服务更看重快速迭代，适合 Python。
- 客户端采集器需要跨平台交付，适合 Go。

## 为什么从 KrakenD 换到 APISIX

| 维度 | KrakenD CE | APISIX |
|---|---|---|
| 请求头透传 | 需在每个端点 `input_headers` 白名单里逐个列出，**漏一个静默丢头**（本项目踩过：网关后所有鉴权请求 400） | 默认透传全部请求头，无需白名单 |
| 路由条数 | 随业务线性增长，本次已到 19 条（`/auth/{resource}`、`/auth/{resource}/{id}`…） | 按上游前缀收敛为 4 条 radixtree 通配路由 |
| 流式响应 | 需 `output_encoding: no-op` | `proxy-buffering: off` 插件 |
| 熔断 | 内置 `qos/circuit-breaker` | 无同名插件，靠 `upstream.timeout` + 重试 |
| 运行时改路由 | 改 `krakend.json` 后重启 | Admin API PUT，即时生效 |
| 插件生态 | 较轻 | 丰富（限流、鉴权、灰度、可观测），后续接 CMDB 子应用更方便 |

## 为什么你这个项目需要它

因为你后面一定会有多服务：

- 登录认证
- AI 人效自动化系统
- 飞书采集插件上报
- AstrBot
- CMDB 智能查询

如果没有网关，前端和采集器会直接耦合多个服务地址，后面扩展会越来越乱。

## 新子系统接入时要做什么

接入不会变复杂，复杂度会集中在统一规约里：

1. 后端先提供 `/healthz`。
2. 后端业务接口统一规划前缀，在 `cps-api-gateway/apisix/routes/` 加一条 json。
3. 执行 `bash scripts_dir/validate-cpo-api-gateway.sh` 做本地校验，再 `bash scripts_dir/bootstrap-routes.sh` 下发。
4. 前端只请求网关地址，不直接写后端内网地址。
5. 登录继续统一走 `auth-all`。
6. 网关负责路由、限流、并发限制、超时、Header 透传。
7. 业务系统自己负责页面、按钮、数据粒度权限。

## 部署

```bash
bash scripts_dir/start-cpo-api-gateway.sh    # 起 etcd + apisix 并下发路由
bash scripts_dir/stop-cpo-api-gateway.sh     # 停止
bash scripts_dir/validate-cpo-api-gateway.sh # 本地校验路由 json
```

端口：业务流量 `:9000`（nginx upstream 不变），Admin API `:9180`（**不要暴露公网**）。

> 本地开发不需要装 APISIX，继续用 KrakenD 二进制即可：
> `bash scripts_dir/start-cpo-api-gateway-binary.sh`。

### APISIX 配置踩过的坑

以下都在真实 APISIX 3.13 上验证过，改配置后建议用一次性容器做 schema 校验：

```bash
docker run --rm -v "$PWD/apisix.yaml:/usr/local/apisix/conf/config.yaml:ro" \
  --entrypoint apisix apache/apisix:3.13.0-debian start -c /usr/local/apisix/conf/config.yaml
```

| 坑 | 现象 | 修法 |
|---|---|---|
| `etcd.host` 缺 scheme | schema 校验拒绝：`failed to match pattern "^https?://"` | 写 `http://etcd:2379` |
| `pass_host: rewrite` 缺 `upstream_host` | Admin API 400：`upstream_host can't be empty` | 补 `upstream_host` |
| `limit-req` 缺 `key` | Admin API 400：`property "key" is required` | 补 `key`（3.13 起必填） |
| Admin API IP 白名单 | **403 Forbidden** | 默认只放行 `127.0.0.1/24`，容器看到的来源是 docker bridge 网关，要配 `deployment.admin.allow_admin` |
| 用了 `proxy-buffering` 插件 | Admin API 400：`unknown plugin` | APISIX 没这个插件（那是 nginx 指令）；实测 SSE 经 APISIX 本来就逐块实时输出 |

## 第三方完整系统接入建议

像 `Nightingale` 这种自带前后端的完整开源系统，建议拆成两段接入：

1. 前端静态资源由 `Nginx` 或前端微应用容器承接。
2. 后端 API 再通过 `APISIX` 或 Nginx 反向代理接到统一入口。

原因很简单：`APISIX` 更适合 API 网关，不适合承接整套第三方前端静态站点和任意静态资源分发。
