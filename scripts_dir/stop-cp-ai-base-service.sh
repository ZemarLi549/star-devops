#!/usr/bin/env bash
# 停止 AI 智能底座服务
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$ROOT_DIR/cps-ai-base-service/.run/cp-ai-base-service.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "cp-ai-base-service 未在运行"
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  echo "cp-ai-base-service stopped (PID $PID)"
else
  echo "cp-ai-base-service 未在运行"
fi
rm -f "$PID_FILE"
