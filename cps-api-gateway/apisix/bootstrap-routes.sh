#!/usr/bin/env bash
# =====================================================================
# 把 routes/*.json 里的声明式路由推送到 APISIX Admin API。
#
#   - 用 PUT（按 route id），所以脚本是幂等的：重复执行只会覆盖同名路由
#   - 推送前先 DELETE 同 id 的旧路由，避免改了 uri 后残留旧规则
#   - 路由文件是唯一事实来源；改路由请改 routes/*.json 后重新执行本脚本
#
# 用法：
#   bash cps-api-gateway/apisix/bootstrap-routes.sh
#   APISIX_ADMIN_URL=http://127.0.0.1:9180 bash .../bootstrap-routes.sh
# =====================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROUTES_DIR="${ROUTES_DIR:-$SCRIPT_DIR/routes}"
APISIX_ADMIN_URL="${APISIX_ADMIN_URL:-http://127.0.0.1:9180}"
APISIX_ADMIN_KEY="${APISIX_ADMIN_KEY:-edd1c9f034335f136f87ad84b625c8f1}"

if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required" >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required (for JSON validation)" >&2
  exit 1
fi

echo "==> 等待 APISIX Admin API 就绪 (${APISIX_ADMIN_URL})"
for i in $(seq 1 60); do
  if curl -fsS -m 2 -H "X-API-KEY: ${APISIX_ADMIN_KEY}" \
      "${APISIX_ADMIN_URL}/apisix/admin/routes" >/dev/null 2>&1; then
    echo "    Admin API 就绪"
    break
  fi
  if [ "$i" -eq 60 ]; then
    echo "    Admin API 60s 内未就绪" >&2
    exit 1
  fi
  sleep 1
done

count=0
for file in "$ROUTES_DIR"/*.json; do
  [ -e "$file" ] || continue
  route_id="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['id'])" "$file")"

  # 本地校验：Admin API 不认识的字段会直接 400，先自己拦一道
  python3 - "$file" <<'PY'
import json, sys
route = json.load(open(sys.argv[1], encoding="utf-8"))
allowed_top = {"id", "name", "desc", "uri", "methods", "upstream", "plugins", "priority", "labels", "status"}
unknown = set(route) - allowed_top
if unknown:
    raise SystemExit("路由 %s 含未知字段: %s" % (route.get("id"), sorted(unknown)))
for key in ("id", "uri", "upstream", "plugins"):
    if key not in route:
        raise SystemExit("路由 %s 缺少必填字段 %s" % (route.get("id"), key))
PY

  echo "==> 下发路由 ${route_id} (${file##*/})"
  # 先删旧路由（改过 uri 时旧规则仍会留在 radixtree 里）
  curl -fsS -m 5 -X DELETE \
    -H "X-API-KEY: ${APISIX_ADMIN_KEY}" \
    "${APISIX_ADMIN_URL}/apisix/admin/routes/${route_id}" >/dev/null 2>&1 || true

  http_code=$(curl -sS -m 10 -o /tmp/apisix-route-resp.json -w '%{http_code}' \
    -X PUT \
    -H "X-API-KEY: ${APISIX_ADMIN_KEY}" \
    -H "Content-Type: application/json" \
    --data-binary "@${file}" \
    "${APISIX_ADMIN_URL}/apisix/admin/routes/${route_id}")

  if [ "$http_code" != "200" ] && [ "$http_code" != "201" ]; then
    echo "    下发失败 HTTP ${http_code}:" >&2
    cat /tmp/apisix-route-resp.json >&2 || true
    echo >&2
    exit 1
  fi
  count=$((count + 1))
done

echo "==> 完成，已下发 ${count} 条路由"
