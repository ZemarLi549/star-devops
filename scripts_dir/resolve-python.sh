#!/usr/bin/env bash
# =====================================================================
# 解析 Python 解释器（供各服务的 start 脚本 source 使用）
#
# 顺序：
#   1. $PYTHON_BIN（显式指定，优先级最高）
#   2. <服务目录>/.venv/bin/python（bootstrap-python-service.sh 建的服务私有 venv）
#   3. $AS_VENV/bin/python（默认 /home/kali/ai_study/as-venv，共享的 AgentScope venv，
#      里面装了 agentscope / psycopg2 等重依赖）
#   4. 系统 python3
#
# ⚠️ 别直接用系统 python3 跑 CMDB / AI 底座：
#    系统 python 里没有 psycopg2（连不上 PG）、也没有 agentscope
#    （AgentScope app 起不来 → /hub/* 页面报 "Couldn't reach the server"）。
# =====================================================================

resolve_python_bin() {
  local service_dir="${1:-}"
  if [[ -n "${PYTHON_BIN:-}" ]]; then
    echo "$PYTHON_BIN"
    return 0
  fi
  if [[ -n "$service_dir" && -x "$service_dir/.venv/bin/python" ]]; then
    echo "$service_dir/.venv/bin/python"
    return 0
  fi
  local shared="${AS_VENV:-/home/kali/ai_study/as-venv}"
  if [[ -x "$shared/bin/python" ]]; then
    echo "$shared/bin/python"
    return 0
  fi
  echo "python3"
}
