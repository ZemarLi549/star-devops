#!/usr/bin/env bash
# 停止 APISIX 网关
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/cps-api-gateway/apisix/docker-compose.yml"

docker compose -f "$COMPOSE_FILE" down
echo "cps-api-gateway (APISIX) stopped"
