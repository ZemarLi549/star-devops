#!/usr/bin/env bash
# 停止 auth-all
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PID_FILE="$ROOT_DIR/auth-all/starter/target/auth-all/.run/auth-all.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "auth-all 未在运行（无 PID 文件）"
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  for _ in $(seq 1 20); do
    kill -0 "$PID" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$PID" 2>/dev/null; then
    echo "auth-all 未优雅退出，强制 kill -9"
    kill -9 "$PID" 2>/dev/null || true
  fi
  echo "auth-all stopped (PID $PID)"
else
  echo "auth-all 未在运行"
fi
rm -f "$PID_FILE"
