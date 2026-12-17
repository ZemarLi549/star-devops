#!/usr/bin/env bash
# =====================================================================
# 初始化 APISIX 路由 + 统一认证链路探活
#
# 与 bootstrap-routes.sh 的关系：
#   bootstrap-routes.sh —— 通用下发脚本（幂等 PUT + 先删同名旧路由）
#   init_apisix_route.sh —— 本脚本：**带统一认证的一键初始化**
#       1. 校验插件文件是否就位
#       2. 调 bootstrap-routes.sh 下发全部路由
#       3. 做一轮「链路探活」：
#          无 token   → 受保护接口应 401（网关挡下）
#          假 token   → 受保护接口应 401（验签失败）
#          真 token   → 受保护接口应 200（放行到后端）
#          注销后复用 → 应 401（Redis 黑名单生效）
#
# 用法：
#   bash cps-api-gateway/apisix/init_apisix_route.sh
#   APISIX_ADMIN_URL=http://127.0.0.1:9180 bash .../init_apisix_route.sh
#   GATEWAY_PORT=9000 bash .../init_apisix_route.sh
#   SKIP_PROBE=1 bash .../init_apisix_route.sh        # 只下发路由，不探活
#   ADMIN_ACCOUNT=admin ADMIN_PASSWORD='xxx' bash ...  # 探活用的登录账号
# =====================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROUTES_DIR="${ROUTES_DIR:-$SCRIPT_DIR/routes}"
PLUGIN_FILE="$SCRIPT_DIR/plugins/cmdb-auth.lua"
APISIX_ADMIN_URL="${APISIX_ADMIN_URL:-http://127.0.0.1:9180}"
GATEWAY_PORT="${GATEWAY_PORT:-9000}"
ADMIN_ACCOUNT="${ADMIN_ACCOUNT:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-star@1q2w}"
# 探活用的受保护接口（CMDB 资源列表），要能代表一条真实业务链路
PROBE_PATH="${PROBE_PATH:-/api/cmdb/ci?typeCode=APP}"

fail() { echo "    ✗ $*" >&2; exit 1; }

echo "==> 检查自定义认证插件"
[[ -f "$PLUGIN_FILE" ]] || fail "缺少插件文件：$PLUGIN_FILE"
echo "    插件就绪：$PLUGIN_FILE"

# 网关与 auth-all 必须用同一把 JWT 密钥。不一致时网关验签必然失败，
# 所有带 token 的请求都会 401 "Invalid or expired token"（很容易误判成前端没带 token）。
echo "==> 检查网关与 auth-all 的 JWT 密钥是否一致"
gw_secret="$(docker exec "${APISIX_CONTAINER:-cpo-api-gateway}" printenv AUTH_JWT_SECRET 2>/dev/null | tr -d '\r\n' || true)"
auth_secret="$(ps aux 2>/dev/null | grep -o 'auth\.jwt\.secret=[^ ]*' | head -1 | cut -d= -f2- || true)"
if [[ -z "$gw_secret" ]]; then
  echo "    警告：读不到网关容器的 AUTH_JWT_SECRET，跳过一致性检查" >&2
elif [[ -z "$auth_secret" ]]; then
  echo "    警告：auth-all 没在跑（读不到它的密钥），跳过一致性检查" >&2
elif [[ "$gw_secret" != "$auth_secret" ]]; then
  fail "网关与 auth-all 的 JWT 密钥不一致（网关 ${#gw_secret} 字节 / auth-all ${#auth_secret} 字节）！
    密钥的唯一事实源是 cps-api-gateway/apisix/.env，两边都应从那里取。"
fi
echo "    密钥一致"

echo "==> 下发路由"
bash "$SCRIPT_DIR/bootstrap-routes.sh"

if [[ "${SKIP_PROBE:-0}" == "1" ]]; then
  echo "==> 跳过探活（SKIP_PROBE=1）"
  exit 0
fi

echo "==> 链路探活"

# 0) 网关是否活着
code=$(curl -s -m 5 -o /dev/null -w '%{http_code}' \
  "http://127.0.0.1:${GATEWAY_PORT}/auth/loginInfo" || echo 000)
[[ "$code" == "000" ]] && fail "网关没响应，先跑 scripts_dir/start-cpo-api-gateway.sh"
echo "    网关存活（:${GATEWAY_PORT}）"

# 1) 免登录接口：应该能通到 auth-all（不是被网关 401 掉）
code=$(curl -s -m 10 -o /tmp/apisix-probe-login.txt -w '%{http_code}' \
  -X POST "http://127.0.0.1:${GATEWAY_PORT}/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"account\":\"${ADMIN_ACCOUNT}\",\"password\":\"${ADMIN_PASSWORD}\"}" || echo 000)
echo "    /auth/login（免登录，携带正确账号）-> HTTP ${code}"
[[ "$code" == "200" ]] || fail "登录接口没走通（HTTP ${code}）：$(head -c 200 /tmp/apisix-probe-login.txt)"

# 拿一个真 token
TOKEN=$(python3 - <<PY
import json
try:
    print(json.load(open("/tmp/apisix-probe-login.txt"))["data"]["tokenInfo"]["token"])
except Exception:
    print("")
PY
)
[[ -n "$TOKEN" ]] || fail "没拿到 token，检查 auth-all 是否在跑"

# 2) 受保护接口：不带 token 应该被网关挡下（401）
code=$(curl -s -m 10 -o /tmp/apisix-probe-noauth.txt -w '%{http_code}' \
  "http://127.0.0.1:${GATEWAY_PORT}${PROBE_PATH}" || echo 000)
echo "    ${PROBE_PATH}（无 token）-> HTTP ${code} $(head -c 120 /tmp/apisix-probe-noauth.txt 2>/dev/null)"
case "$code" in
  401) echo "    ✓ 网关统一认证生效：未带 token 被挡在网关" ;;
  000) fail "网关没响应" ;;
  *)   fail "期望 401，实际 ${code}（插件可能没生效）" ;;
esac

# 3) 受保护接口：带假 token 应该验签失败（401）
code=$(curl -s -m 10 -o /tmp/apisix-probe-bad.txt -w '%{http_code}' \
  "http://127.0.0.1:${GATEWAY_PORT}${PROBE_PATH}" \
  -H "Token: not-a-jwt" || echo 000)
echo "    ${PROBE_PATH}（假 token）-> HTTP ${code} $(head -c 120 /tmp/apisix-probe-bad.txt 2>/dev/null)"
case "$code" in
  401) echo "    ✓ 假 token 被验签拦下" ;;
  *)   fail "期望 401，实际 ${code}" ;;
esac

# 4) 受保护接口：带真 token 应该放行到后端
code=$(curl -s -m 20 -o /tmp/apisix-probe-auth.txt -w '%{http_code}' \
  "http://127.0.0.1:${GATEWAY_PORT}${PROBE_PATH}" \
  -H "Token: ${TOKEN}" || echo 000)
echo "    ${PROBE_PATH}（真 token）-> HTTP ${code}"
case "$code" in
  200) echo "    ✓ 带 token 放行正常" ;;
  *)   fail "带 token 仍然失败，响应：$(head -c 200 /tmp/apisix-probe-auth.txt 2>/dev/null)" ;;
esac

# 5) 注销后 token 应立即失效（Redis 黑名单）
logout_code=$(curl -s -m 10 -o /dev/null -w '%{http_code}' \
  -X POST "http://127.0.0.1:${GATEWAY_PORT}/auth/logout" \
  -H "Token: ${TOKEN}" -H 'Content-Type: application/json' -d '{}' || echo 000)
code=$(curl -s -m 10 -o /tmp/apisix-probe-revoked.txt -w '%{http_code}' \
  "http://127.0.0.1:${GATEWAY_PORT}${PROBE_PATH}" \
  -H "Token: ${TOKEN}" || echo 000)
echo "    注销后复用同一 token -> HTTP ${code} $(head -c 120 /tmp/apisix-probe-revoked.txt 2>/dev/null)"
case "$code" in
  401) echo "    ✓ 注销后 token 立即失效（Redis 黑名单生效，logout=${logout_code}）" ;;
  *)   fail "注销后 token 仍然可用（期望 401，实际 ${code}）" ;;
esac

echo "==> APISIX 路由初始化完成（统一认证已启用）"
