#!/usr/bin/env bash
# 启动 auth-all（RBAC / 部门 / 授权服务），默认 :9004
#
# 注意：必须关掉 Nacos 注册，否则注册 failFast 会让应用起不来。
# 数据源在 auth-all/local-dev-application.yaml 里配置（当前统一走 MySQL aiops_resource）。
set -euo pipefail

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
nohup java -jar auth-all.jar \
  --spring.config.location="file:$CONFIG_FILE" \
  --spring.cloud.nacos.config.enabled=false \
  --spring.cloud.nacos.discovery.enabled=false \
  --spring.cloud.service-registry.auto-registration.enabled=false \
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
