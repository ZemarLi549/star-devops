#!/usr/bin/env bash
# 停止 AI 能力平台
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$ROOT_DIR/cps-ai-platform/.run/cp-ai-platform.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "cp-ai-platform 未在运行"
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  echo "cp-ai-platform stopped (PID $PID)"
else
  echo "cp-ai-platform 未在运行"
fi
rm -f "$PID_FILE"
