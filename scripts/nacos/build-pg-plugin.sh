#!/usr/bin/env bash
# 构建 Nacos 的 PostgreSQL 数据源插件（官方未随服务端发布，只能自行编译）
#
# 背景：
#   Nacos 3.0.0 / 3.1.2 的服务端镜像里，nacos-datasource-plugin-*.jar 只实现了
#   mysql / derby，直接把 db.url.0 指向 PostgreSQL 会启动失败：
#     [MapperManager] Failed to find the datasource,dataSource:postgresql
#
#   官方插件仓库 nacos-group/nacos-plugin 的 3.1.x 分支里有
#   nacos-postgresql-datasource-plugin-ext（**就是给 3.1.x 用的官方 PG 实现**），
#   但没有发布到 Maven 中央仓库，得自己编。
#
#   3.0.x 没有对应的 tag，本脚本另外提供了一份「3.1.x 回移到 3.0.0」的产物
#   （见 scripts/nacos/pg-plugin/ 里的说明）。
#
# 用法：
#   ./scripts/nacos/build-pg-plugin.sh            # 编官方 3.1.x 插件
#   ./scripts/nacos/build-pg-plugin.sh --30       # 编 3.0.0 回移版
#
# 产物：
#   scripts/nacos/plugins/nacos-postgresql-datasource-plugin-3.1.x.jar
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
OUT_DIR="$ROOT_DIR/scripts/nacos/plugins"
MAVEN_IMAGE="${MAVEN_IMAGE:-maven:3.9-eclipse-temurin-17}"
PLUGIN_REPO="https://github.com/nacos-group/nacos-plugin.git"
PLUGIN_TAG="${PLUGIN_TAG:-3.1.x.2}"
WORK_DIR="${WORK_DIR:-/tmp/nacos-plugin-build}"

MODE="${1:-3.1.x}"

mkdir -p "$OUT_DIR"

if [[ "$MODE" == "30" ]]; then
  echo "==> 构建 3.0.0 回移版插件（源码在 scripts/nacos/pg-plugin/）"
  docker run --rm \
    -v "$ROOT_DIR/scripts/nacos/pg-plugin":/build \
    -v "$ROOT_DIR/.m2":/root/.m2 \
    -w /build \
    "$MAVEN_IMAGE" \
    mvn -B clean package
  cp "$ROOT_DIR/scripts/nacos/pg-plugin/target/nacos-postgresql-datasource-plugin.jar" \
     "$OUT_DIR/nacos-postgresql-datasource-plugin-3.0.0.jar"
else
  echo "==> 拉取官方插件仓库 $PLUGIN_REPO @ $PLUGIN_TAG"
  rm -rf "$WORK_DIR"
  git clone --depth 1 --branch "$PLUGIN_TAG" "$PLUGIN_REPO" "$WORK_DIR"

  echo "==> 编译 nacos-postgresql-datasource-plugin-ext（依赖 nacos-datasource-plugin 3.1.1）"
  docker run --rm \
    -v "$WORK_DIR":/build \
    -v "$ROOT_DIR/.m2":/root/.m2 \
    -w /build \
    "$MAVEN_IMAGE" \
    mvn -B -pl nacos-datasource-plugin-ext/nacos-datasource-plugin-ext-base,nacos-datasource-plugin-ext/nacos-postgresql-datasource-plugin-ext -am package -DskipTests

  cp "$WORK_DIR/nacos-datasource-plugin-ext/nacos-postgresql-datasource-plugin-ext/target/nacos-postgresql-datasource-plugin-ext-1.0.0-SNAPSHOT.jar" \
     "$OUT_DIR/nacos-postgresql-datasource-plugin-3.1.x.jar"
fi

if [[ ! -f "$OUT_DIR/postgresql-42.7.3.jar" ]]; then
  echo "==> 下载 PostgreSQL JDBC 驱动"
  curl -sSLo "$OUT_DIR/postgresql-42.7.3.jar" \
    "https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.3/postgresql-42.7.3.jar"
fi

echo "==> 产物："
ls -l "$OUT_DIR"
echo "把这两个 jar 挂进容器的 /home/nacos/plugins 目录即可（见 docs/Nacos3.1.2单机部署.md）"
