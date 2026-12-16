#!/usr/bin/env bash
# 启动 AI 智能底座服务（cps-ai-base-service，默认 :9073，另起 AgentScope app :8001）
#
# 底座 = AgentScope 运行时 + 对话编排 + Agent/会话管理，
# 工具由各业务域（如 CMDB 的 :9071 MCP Server）提供。
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SERVICE_DIR="$ROOT_DIR/cps-ai-base-service"
RUN_DIR="$SERVICE_DIR/.run"
LOG_FILE="$SERVICE_DIR/logs/ai-base-service.out"
PID_FILE="$RUN_DIR/cp-ai-base-service.pid"

cd "$SERVICE_DIR"
mkdir -p "$RUN_DIR" "$(dirname "$LOG_FILE")"

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "cp-ai-base-service already running with PID $PID"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

export CONFIG_FILE="${CONFIG_FILE:-$SERVICE_DIR/config/application.yaml}"
export SERVER_PORT="${SERVER_PORT:-9073}"

# AgentScope 工作区：整个平台共用一份（由 AI 底座物化，CMDB 侧的自测也读它）
export AI_WORKSPACE="${AI_WORKSPACE:-$ROOT_DIR/workspace}"

# LLM 密钥从环境变量透传（不落配置文件）
export AI_API_KEY="${AI_API_KEY:-${ANTHROPIC_AUTH_TOKEN:-}}"

nohup python3 -u run.py >"$LOG_FILE" 2>&1 &
echo $! >"$PID_FILE"

for _ in $(seq 1 30); do
  if curl -fsS -m 2 "http://127.0.0.1:${SERVER_PORT}/healthz" >/dev/null 2>&1; then
    echo "cp-ai-base-service started (PID $(cat "$PID_FILE")) on :${SERVER_PORT}"
    exit 0
  fi
  sleep 1
done

echo "cp-ai-base-service 启动失败，日志见 $LOG_FILE" >&2
tail -20 "$LOG_FILE" >&2 || true
exit 1
