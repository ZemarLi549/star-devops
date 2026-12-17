#!/usr/bin/env bash
# 启动 auth-all（RBAC / 部门 / 授权服务），默认 :9004
#
# Nacos 策略：只做**服务注册**（注册中心），不做配置中心
#   - 服务注册到 Nacos 后，APISIX 网关后续可以用 discovery_type=nacos
#     做上游动态发现（见 docs/APISIX网关部署.md）。
#   - 数据源在 auth-all/local-dev-application.yaml 里配置（当前统一走 MySQL aiops_resource）。
set -euo pipefail

# setsid：让服务脱离当前进程组 —— 终端/会话被回收时不会被一起杀掉

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
AUTH_DIR="$ROOT_DIR/auth-all/starter/target/auth-all"
CONFIG_FILE="${AUTH_CONFIG:-$ROOT_DIR/auth-all/local-dev-application.yaml}"
RUN_DIR="$AUTH_DIR/.run"
LOG_FILE="$AUTH_DIR/logs/auth-all.out"
PID_FILE="$RUN_DIR/auth-all.pid"

if [[ ! -f "$AUTH_DIR/auth-all.jar" ]]; then
  echo "找不到 auth-all.jar：$AUTH_DIR/auth-all.jar（先在 auth-all 下 mvn package）" >&2
  exit 1
fi

mkdir -p "$RUN_DIR" "$(dirname "$LOG_FILE")"

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "auth-all already running with PID $PID"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

cd "$AUTH_DIR"
# JWT 签名密钥：与 APISIX 网关同一把（网关要做本地验签）。
# 必须 >= 64 字节（HS512）。生产从环境/密钥管理下发。
# 密钥的**唯一事实源**：cps-api-gateway/apisix/.env（网关 compose 也读它）。
# 两边必须完全一致，否则网关验签失败，所有带 token 的请求都会 401
# "Invalid or expired token"（很难一眼看出是密钥不一致）。
AUTH_ENV_FILE="$ROOT_DIR/cps-api-gateway/apisix/.env"
if [[ -z "${AUTH_JWT_SECRET:-}" && -f "$AUTH_ENV_FILE" ]]; then
  AUTH_JWT_SECRET="$(grep -E '^AUTH_JWT_SECRET=' "$AUTH_ENV_FILE" | head -1 | cut -d= -f2-)"
fi
AUTH_JWT_SECRET="${AUTH_JWT_SECRET:-}"
if [[ -z "$AUTH_JWT_SECRET" ]]; then
  echo "没有 AUTH_JWT_SECRET：请在 $AUTH_ENV_FILE 里设置，或用环境变量传入" >&2
  exit 1
fi
export AUTH_JWT_SECRET

# 配置加载：**必须用 additional-location，不能用 location**
#   - location 会「替换」默认搜索路径（classpath:/、file:./config/ …），
#     于是部署目录里的 config/bootstrap.yml 读不到 → spring.application.name 丢失
#     → Nacos 注册时 serviceId 为空，日志里只有一句
#     "No service to register for nacos client..."
#   - additional-location 是「追加」，默认路径照旧（config/bootstrap.yml 里有
#     spring.application.name=auth 以及 Nacos 地址/命名空间），
#     本地配置文件以更高优先级覆盖同名项。
#
# Nacos 参数说明：
#   - config：开配置中心。namespace=st-observable、group=auth-all、dataId=application.yaml
#     （见部署目录 config/bootstrap.yml 的 extension-configs）。
#     本地文件是**种子**，改完要用 scripts/nacos/publish_config.py 推上去才生效。
#     NACOS_CONFIG_ENABLED=false 可临时关掉（只读本地文件）。
#   - discovery：开注册中心，服务注册到 Nacos。
#   - fail-fast=false：注册/配置拉取失败不拖垮应用。
#   - NACOS_REGISTER_ENABLED=false 可临时关掉注册（排查时用）。
setsid nohup java -Dauth.jwt.secret="${AUTH_JWT_SECRET}" -jar auth-all.jar \
  --spring.config.additional-location="file:$CONFIG_FILE" \
  --spring.cloud.nacos.config.enabled="${NACOS_CONFIG_ENABLED:-true}" \
  --spring.cloud.nacos.discovery.enabled=true \
  --spring.cloud.nacos.discovery.register-enabled="${NACOS_REGISTER_ENABLED:-true}" \
  --spring.cloud.service-registry.auto-registration.enabled="${NACOS_REGISTER_ENABLED:-true}" \
  --spring.cloud.nacos.discovery.fail-fast=false \
  >"$LOG_FILE" 2>&1 &
echo $! >"$PID_FILE"

for _ in $(seq 1 90); do
  if curl -fsS -m 2 "http://127.0.0.1:9004/auth/sys/user/detail" >/dev/null 2>&1 \
     || curl -fsS -m 2 "http://127.0.0.1:9004/actuator/health" >/dev/null 2>&1 \
     || ss -lnt 2>/dev/null | grep -q ':9004 '; then
    echo "auth-all started (PID $(cat "$PID_FILE")) on :9004"
    exit 0
  fi
  if ! kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "auth-all 启动失败，日志见 $LOG_FILE" >&2
    tail -30 "$LOG_FILE" >&2 || true
    exit 1
  fi
  sleep 1
done

echo "auth-all 启动超时，日志见 $LOG_FILE" >&2
tail -30 "$LOG_FILE" >&2 || true
exit 1
