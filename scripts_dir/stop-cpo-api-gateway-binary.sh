#!/usr/bin/env bash
# ===========================================================
# 本地开发用的 KrakenD 二进制版网关。
#
# 生产网关已切换为 Apache APISIX（见 cps-api-gateway/apisix/ 与
# scripts_dir/start-cpo-api-gateway.sh），本脚本仅供本地开发环境使用。
# ===========================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$ROOT_DIR/cps-api-gateway/.local/run/cps-api-gateway.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "cps-api-gateway binary pid file not found"
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  for _ in {1..20}; do
    if kill -0 "$PID" 2>/dev/null; then
      sleep 0.2
    else
      break
    fi
  done
fi

rm -f "$PID_FILE"
echo "cps-api-gateway binary stopped"
