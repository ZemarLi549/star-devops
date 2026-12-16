# legacy-krakend

生产网关已从 **KrakenD CE** 切换为 **Apache APISIX**，当前配置在同级目录的 `../apisix/`。

本目录保留旧实现，**仅用于紧急回滚**，不再参与日常部署。

## 回滚步骤

```bash
cd cps-api-gateway/legacy-krakend
# 1) 停掉 APISIX
bash ../../../scripts_dir/stop-cpo-api-gateway.sh

# 2) 用 KrakenD 起起来（Docker 版）
docker compose -f docker-compose.yml up -d --build

# 3) 如果当初用的是二进制版
#    bash scripts_dir/install-krakend-binary.sh
#    bash scripts_dir/start-cpo-api-gateway-binary.sh
```

回滚后请确认 `krakend.json` 里的 `input_headers` 是否包含 `Token` 与 `Workspace-Id`
（KrakenD 会丢弃未列出的请求头，漏了会导致所有鉴权请求 400）。

## 为什么切换

| 维度 | KrakenD CE | APISIX |
|---|---|---|
| 请求头透传 | 需在每个端点白名单里列 `input_headers`，**漏一个就静默丢头**（本项目踩过：网关后所有鉴权请求 400） | 默认透传全部请求头，无白名单 |
| 配置形态 | 单个 `krakend.json`，端点数量随业务增长（本次已到 19 条） | 路由按上游收敛为 4 条 + 声明式 json 文件，Admin API 可运行时调整 |
| 流式响应 | 需 `output_encoding: no-op` | `proxy-buffering: off` 插件 |
| 熔断 | 内置 `qos/circuit-breaker` | 无同名插件，靠 `upstream.timeout` + 重试 |
| 生态 | 较轻 | 插件生态丰富（限流、鉴权、灰度、可观测），后续接 CMDB 子应用更方便 |
