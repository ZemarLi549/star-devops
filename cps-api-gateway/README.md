# cps-api-gateway

`cps-api-gateway` 是鑫图平台的统一 API 网关服务，当前实现为 **Apache APISIX**。

## 当前选型

- 实现：`Apache APISIX 3.13`（`role: traditional` + etcd 存路由）
- 运行方式：`docker compose`（`apisix/docker-compose.yml`，含 etcd）
- 配置方式：声明式路由文件 `apisix/routes/*.json`，由 `apisix/bootstrap-routes.sh` 推送到 Admin API
- 管理方式：`scripts_dir/start-cpo-api-gateway.sh` / `stop-cpo-api-gateway.sh` / `validate-cpo-api-gateway.sh`

> 旧实现 KrakenD CE 已归档在 `legacy-krakend/`，仅供紧急回滚，见该目录下的 README。
>
> **本地开发不需要装 APISIX** —— 本机继续用 KrakenD 二进制：
> `bash scripts_dir/start-cpo-api-gateway-binary.sh`。生产才用 APISIX。

## 作用

- 为前端微应用、飞书采集插件、AstrBot、CMDB 子应用提供统一入口。
- 按路径前缀把请求转发到 `auth-all`、`cps-ai-productivity-service`、AstrBot 等后端。
- 统一承接路由、限流、并发限制、超时和错误处理。
- 让业务服务不直接暴露给前端。

## 当前路由

路由按**上游前缀**收敛为 4 条（radixtree 通配符 `*` 匹配任意层级路径）：

| 路由 | 上游 | 限流 | 说明 |
|---|---|---|---|
| `/auth/*` | `host.docker.internal:9004` | 300/min/IP | 统一登录、菜单、权限点（auth-all） |
| `/api/productivity/*` | `host.docker.internal:9060` | 200/min/IP | AI 人效服务 |
| `/api/astrbot/*` | `host.docker.internal:6185` | 120/min/IP | AstrBot 对话网关（SSE 流式透传） |
| `/api/cmdb/*` | `host.docker.internal:9070` | 200/min/IP | CMDB 智能查询（含 SSE 对话） |

> 对比旧 KrakenD 的 19 个端点：`/auth/{resource}`、`/auth/{resource}/{id}`、
> `/auth/{resource}/{id}/{action}`、`/auth/{resource}/{id}/{action}/{sub}` … 这些
> 逐段展开的通配路由收敛成一条 `/auth/*` 即可覆盖全部深度。

## 目录

```
cps-api-gateway/
├── apisix/
│   ├── apisix.yaml            # APISIX 基础配置（etcd 地址、监听端口、Admin API）
│   ├── docker-compose.yml     # etcd + apisix
│   ├── bootstrap-routes.sh    # 把 routes/*.json 推送到 Admin API（幂等）
│   └── routes/                # 声明式路由（唯一事实来源）
│       ├── auth-all.json
│       ├── ai-productivity.json
│       ├── astrbot.json
│       └── cmdb.json
└── legacy-krakend/            # 旧 KrakenD 实现，仅供回滚
```

## 本地启动

```bash
bash scripts_dir/start-cpo-api-gateway.sh
```

停止：

```bash
bash scripts_dir/stop-cpo-api-gateway.sh
```

配置校验（纯本地，不发网络请求）：

```bash
bash scripts_dir/validate-cpo-api-gateway.sh
```

## 新增一条路由

1. 在 `apisix/routes/` 下新建 json，参考现有文件（`uri` 用 `*` 通配，`plugins.limit-count` 配限流）。
2. 执行 `bash scripts_dir/validate-cpo-api-gateway.sh` 做本地校验。
3. 执行 `bash scripts_dir/start-cpo-api-gateway.sh`（或单独 `bash cps-api-gateway/apisix/bootstrap-routes.sh`）下发。

路由 json 会直接 PUT 到 Admin API，未知字段会导致下发失败，因此本地校验脚本会先拦一道。

## 注意事项

这些坑都在真实 APISIX 3.13 上验证过（配置 schema 校验 + Admin API 拒绝 + 端到端请求）：

- **上游地址用 `host.docker.internal`**：APISIX 跑在容器里，业务服务跑在宿主机，
  compose 里已配 `extra_hosts: host.docker.internal:host-gateway`。
- **`etcd.host` 必须带 scheme**：写成 `etcd:2379` 会被 schema 校验拒绝，要写 `http://etcd:2379`。
- **`pass_host: rewrite` 必须同时给 `upstream_host`**：否则 Admin API 报
  `upstream_host can't be empty when pass_host is rewrite`。
- **`limit-req` 必填 `rate` / `burst` / `key`**（3.13 起 `key` 是必填），少一个直接 400。
- **Admin API 默认只放行 `127.0.0.1/24`**：宿主机通过 `127.0.0.1:9180` 访问时，容器看到的来源
  是 docker bridge 网关（172.17.0.1 之类），不放行会 **403 Forbidden**。
  `apisix.yaml` 的 `deployment.admin.allow_admin` 已放行私网段，且 9180 只绑宿主机回环。
- **Admin API（9180）不要暴露公网**，它能改全量路由。
- **Admin API 在 9180**（`deployment.admin.admin_listen`），`admin_key` 是
  `{name, key, role}` 列表格式，请求头 `X-API-KEY` 的值要等于其中某个 `key`。
- **不要给 auth-all 配 `/healthz` 主动健康检查**：它没有这个路径（正确的是 `/auth/actuator/health`，
  且需要鉴权），配错会导致节点被判定不健康进而全量 503。
- **SSE 不需要额外配置**：APISIX 没有 `proxy-buffering` 插件（那是 nginx 指令），
  实测流式响应经 APISIX 仍是逐块实时输出，只要 `upstream.timeout.read` 给够（这里 3600s）。
- APISIX 默认透传全部请求头，不像 KrakenD 需要 `input_headers` 白名单 —— 这正是切换的收益之一。
- **每次启动都要重新下发路由**：`start-cpo-api-gateway.sh` 已经自动调用
  `bootstrap-routes.sh`；改了 `routes/*.json` 后单独跑一次 `bootstrap-routes.sh` 即可，**不用重启网关**。
