#!/usr/bin/env bash
# ===========================================================
# 本地开发用的 KrakenD 二进制版网关。
#
# 生产网关已切换为 Apache APISIX（见 cps-api-gateway/apisix/ 与
# scripts_dir/start-cpo-api-gateway.sh），本脚本仅供本地开发环境使用。
# ===========================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
KRAKEND_BIN="${KRAKEND_BIN:-$ROOT_DIR/cps-api-gateway/.local/bin/krakend}"

if [[ ! -x "$KRAKEND_BIN" ]]; then
  echo "KrakenD binary not found at $KRAKEND_BIN" >&2
  echo "Run scripts_dir/install-krakend-binary.sh first." >&2
  exit 1
fi

"$KRAKEND_BIN" check -d -c "$ROOT_DIR/cps-api-gateway/legacy-krakend/krakend.json"
