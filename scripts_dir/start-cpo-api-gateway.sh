#!/usr/bin/env bash
# 启动 APISIX 网关（docker compose + etcd），并下发声明式路由
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/cps-api-gateway/apisix/docker-compose.yml"
GATEWAY_PORT="${GATEWAY_PORT:-9000}"

cd "$ROOT_DIR/cps-api-gateway/apisix"
docker compose -f "$COMPOSE_FILE" up -d

# Dashboard（可视化查看路由）：容器内 9000 → 宿主机 127.0.0.1:9090
echo "==> APISIX Dashboard：http://127.0.0.1:9090/ （默认 admin/admin，见 dashboard/conf.yaml）"

echo "==> APISIX 容器已启动，下发声明式路由"
bash "$ROOT_DIR/cps-api-gateway/apisix/bootstrap-routes.sh"

# 容器里没有 curl/wget，healthcheck 只能做 `nginx -t` 的配置体检；
# 这里从宿主机做一次**真实链路**探活。
# 注意：/api/cmdb/* 走网关统一认证，没带 token 返回 401 是**正常**的，
# 说明网关活着且鉴权插件已生效；200 则说明路由通了但可能没挂鉴权。
echo "==> 链路探活"
probe_ok=0
for _ in $(seq 1 30); do
  code="$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${GATEWAY_PORT}/api/cmdb/ci-types" || echo 000)"
  case "$code" in
    401)
      echo "    网关正常（/api/cmdb/ci-types -> 401，统一认证已生效）"
      probe_ok=1; break ;;
    200)
      echo "    网关正常（/api/cmdb/ci-types -> 200）"
      probe_ok=1; break ;;
  esac
  sleep 1
done
if [[ "$probe_ok" != "1" ]]; then
  echo "    警告：网关未在 ${GATEWAY_PORT} 正常响应，业务路由可能还没起来" >&2
  docker compose -f "$COMPOSE_FILE" logs --tail 30 apisix >&2 || true
fi

echo "==> 完整初始化（含统一认证探活）：bash cps-api-gateway/apisix/init_apisix_route.sh"
echo "cps-api-gateway (APISIX) started"
