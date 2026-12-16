#!/usr/bin/env bash
# 启动 APISIX 网关（docker compose + etcd），并下发声明式路由
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/cps-api-gateway/apisix/docker-compose.yml"
GATEWAY_PORT="${GATEWAY_PORT:-9000}"

cd "$ROOT_DIR/cps-api-gateway/apisix"
docker compose -f "$COMPOSE_FILE" up -d

echo "==> APISIX 容器已启动，下发声明式路由"
bash "$ROOT_DIR/cps-api-gateway/apisix/bootstrap-routes.sh"

# 容器里没有 curl/wget，healthcheck 只能做 `nginx -t` 的配置体检；
# 这里从宿主机做一次**真实链路**探活：随便打一个业务路由（不需要 token 也会返回业务码）。
echo "==> 链路探活"
probe_ok=0
for _ in $(seq 1 30); do
  code="$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${GATEWAY_PORT}/api/cmdb/ci-types" || echo 000)"
  if [[ "$code" == "200" ]]; then
    echo "    网关正常（/api/cmdb/ci-types -> 200）"
    probe_ok=1
    break
  fi
  sleep 1
done
if [[ "$probe_ok" != "1" ]]; then
  echo "    警告：网关未在 ${GATEWAY_PORT} 正常响应，业务路由可能还没起来" >&2
  docker compose -f "$COMPOSE_FILE" logs --tail 30 apisix >&2 || true
fi

echo "cps-api-gateway (APISIX) started"
