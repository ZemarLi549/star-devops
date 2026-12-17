#!/usr/bin/env bash
# 启动 AI 能力平台（cps-ai-platform，默认 :9073，另起 AgentScope app :8001）
#
# 底座（对话/装配/会话）与治理（Skill/MCP/插件/授权/飞书）合并在这一个服务里。
set -euo pipefail

# setsid：让服务脱离当前进程组 —— 终端/会话被回收时不会被一起杀掉

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$ROOT_DIR/scripts_dir/resolve-python.sh"
SERVICE_DIR="$ROOT_DIR/cps-ai-platform"
RUN_DIR="$SERVICE_DIR/.run"
LOG_FILE="$SERVICE_DIR/logs/ai-platform.out"
PID_FILE="$RUN_DIR/cp-ai-platform.pid"

cd "$SERVICE_DIR"
mkdir -p "$RUN_DIR" "$(dirname "$LOG_FILE")"

if [[ -f "$PID_FILE" ]]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "cp-ai-platform already running with PID $PID"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

export CONFIG_FILE="${CONFIG_FILE:-$SERVICE_DIR/config/application.yaml}"
export SERVER_PORT="${SERVER_PORT:-9073}"

# AgentScope 工作区 + ReMe 记忆：多实例部署时挂共享存储（NFS）
export AI_WORKSPACE="${AI_WORKSPACE:-$ROOT_DIR/workspace}"
export AI_MEMORY_DIR="${AI_MEMORY_DIR:-$AI_WORKSPACE/memory}"

# LLM 密钥从环境变量透传（不落配置文件）
export AI_API_KEY="${AI_API_KEY:-${ANTHROPIC_AUTH_TOKEN:-}}"

# 解释器解析：$PYTHON_BIN > 服务 .venv > 共享 as-venv > python3
# （系统 python3 里没有 psycopg2 / agentscope，会让 PG 连接和 AgentScope app 起不来）
PYTHON_BIN_RESOLVED="$(resolve_python_bin "$SERVICE_DIR")"
echo "    python: $PYTHON_BIN_RESOLVED"

setsid nohup "$PYTHON_BIN_RESOLVED" -u run.py >"$LOG_FILE" 2>&1 &
echo $! >"$PID_FILE"

for _ in $(seq 1 30); do
  if curl -fsS -m 2 "http://127.0.0.1:${SERVER_PORT}/healthz" >/dev/null 2>&1; then
    echo "cp-ai-platform started (PID $(cat "$PID_FILE")) on :${SERVER_PORT}"
    exit 0
  fi
  sleep 1
done

echo "cp-ai-platform 启动失败，日志见 $LOG_FILE" >&2
tail -20 "$LOG_FILE" >&2 || true
exit 1
