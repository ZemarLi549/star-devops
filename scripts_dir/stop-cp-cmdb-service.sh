#!/usr/bin/env bash
# 停止 CMDB 智能查询服务
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$ROOT_DIR/cps-cmdb-service/.run/cp-cmdb-service.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "cp-cmdb-service 未在运行"
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  echo "cp-cmdb-service stopped (PID $PID)"
else
  echo "cp-cmdb-service 未在运行"
fi
rm -f "$PID_FILE"
