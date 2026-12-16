#!/usr/bin/env bash
# 校验 APISIX 声明式路由配置（不发网络请求，纯本地校验）
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ROUTES_DIR="$ROOT_DIR/cps-api-gateway/apisix/routes"

fail=0
for file in "$ROUTES_DIR"/*.json; do
  [ -e "$file" ] || continue
  if python3 - "$file" <<'PY'
import json, sys

path = sys.argv[1]
route = json.load(open(path, encoding="utf-8"))

allowed_top = {"id", "name", "desc", "uri", "methods", "upstream", "plugins", "priority", "labels", "status"}
errors = []

unknown = set(route) - allowed_top
if unknown:
    errors.append("含未知字段: %s" % sorted(unknown))

for key in ("id", "uri", "upstream", "plugins"):
    if key not in route:
        errors.append("缺少必填字段 %s" % key)

uri = route.get("uri", "")
if not uri.startswith("/"):
    errors.append("uri 必须以 / 开头: %r" % uri)
if "*" not in uri:
    errors.append("uri 应使用 radixtree 通配符 *: %r" % uri)

upstream = route.get("upstream", {})
nodes = upstream.get("nodes") or {}
if not nodes:
    errors.append("upstream.nodes 为空")
for node in nodes:
    if ":" not in node:
        errors.append("upstream 节点缺少端口: %r" % node)

plugins = route.get("plugins", {})
if "limit-count" not in plugins:
    errors.append("缺少 limit-count 限流插件")

if errors:
    print("[FAIL] %s" % path)
    for e in errors:
        print("       - %s" % e)
    sys.exit(1)

print("[OK]   %s  -> %s" % (path, ", ".join(nodes)))
PY
  then
    :
  else
    fail=1
  fi
done

if [ "$fail" -ne 0 ]; then
  echo "APISIX 路由配置校验失败" >&2
  exit 1
fi

echo "APISIX 路由配置校验通过"
