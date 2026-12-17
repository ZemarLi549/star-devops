#!/usr/bin/env bash
# 本机（192.168.32.128）单节点 Nacos 3.1.2 + PostgreSQL 启动脚本
#
#   8848 主服务 / 9848 gRPC / 8090→8080 控制台
#   PG: 192.168.32.128:5432/nacos_config
#
# 用法：
#   ./scripts/nacos/run-standalone.sh          # 启动（已存在则先删）
#   ./scripts/nacos/run-standalone.sh stop     # 停止
#   ./scripts/nacos/run-standalone.sh restart  # 重启
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
PLUGINS_DIR="$ROOT_DIR/scripts/nacos/plugins"
CONTAINER="star-nacos"

PG_HOST="${PG_HOST:-192.168.32.128}"
PG_PORT="${PG_PORT:-5432}"
PG_DB="${PG_DB:-nacos_config}"
PG_USER="${PG_USER:-postgres}"
PG_PASSWORD="${PG_PASSWORD:-lzx666666}"
CONSOLE_PORT="${CONSOLE_PORT:-8090}"

PG_ARGS="--db.num=1 \
--db.url.0=jdbc:postgresql://${PG_HOST}:${PG_PORT}/${PG_DB}?currentSchema=public \
--db.user.0=${PG_USER} \
--db.password.0=${PG_PASSWORD} \
--db.pool.config.driverClassName=org.postgresql.Driver \
--spring.sql.init.mode=never \
--nacos.core.api.compatibility.console.enabled=true"

stop() {
  docker rm -f "$CONTAINER" >/dev/null 2>&1 && echo "已停止并删除 $CONTAINER" || echo "$CONTAINER 未运行"
}

start() {
  if [[ ! -f "$PLUGINS_DIR/nacos-postgresql-datasource-plugin-3.1.x.jar" || ! -f "$PLUGINS_DIR/postgresql-42.7.3.jar" ]]; then
    echo "缺少插件，先执行：./scripts/nacos/build-pg-plugin.sh" >&2
    exit 1
  fi
  stop
  docker run -itd --name "$CONTAINER" \
    --restart unless-stopped \
    -p 8848:8848 -p 9848:9848 -p "${CONSOLE_PORT}:8080" \
    -v "$PLUGINS_DIR":/home/nacos/plugins \
    -e MODE=standalone \
    -e SPRING_DATASOURCE_PLATFORM=postgresql \
    -e NACOS_AUTH_ENABLE=false \
    -e "NACOS_AUTH_TOKEN=SecretKey012345678901234567890123456789012345678901234567890123456789" \
    -e NACOS_AUTH_IDENTITY_KEY=serverIdentity \
    -e NACOS_AUTH_IDENTITY_VALUE=security \
    -e "JAVA_OPT_EXT=${PG_ARGS}" \
    -e JVM_XMS=512m -e JVM_XMX=512m -e JVM_XMN=256m \
    nacos/nacos-server:v3.1.2 >/dev/null
  echo "$CONTAINER 已创建，等待启动（约 30~60 秒）..."
  for _ in $(seq 1 90); do
    if docker exec "$CONTAINER" grep -q "Nacos started successfully" /home/nacos/logs/nacos.log 2>/dev/null; then
      echo "启动完成："
      docker exec "$CONTAINER" grep -E "Nacos started successfully|Console started successfully" /home/nacos/logs/nacos.log | tail -2
      echo "控制台：http://127.0.0.1:${CONSOLE_PORT}/  （nacos / nacos）"
      return 0
    fi
    sleep 2
  done
  echo "启动超时，日志：" >&2
  docker logs "$CONTAINER" 2>&1 | tail -20 >&2
  exit 1
}

case "${1:-start}" in
  start) start ;;
  stop) stop ;;
  restart) start ;;
  *) echo "用法: $0 [start|stop|restart]" >&2; exit 1 ;;
esac
