# Nacos 3.1.2 + PostgreSQL 落地物料

Nacos 3.x（3.0.0 / 3.1.2）官方**没有** PostgreSQL 数据源支持，本目录是让
`nacos/nacos-server:v3.1.2` 跑在 PostgreSQL 上所需的全部物料。

| 文件 | 说明 |
| --- | --- |
| `plugins/nacos-postgresql-datasource-plugin-3.1.x.jar` | **官方 3.1.x 的 PG 数据源插件**（取自 nacos-group/nacos-plugin tag `3.1.x.2`，自行编译） |
| `plugins/nacos-postgresql-datasource-plugin-3.0.0.jar` | 3.0.0 专用：把 3.1.x 实现回移到 3.0.0 API 的版本 |
| `plugins/postgresql-42.7.3.jar` | PostgreSQL JDBC 驱动，Nacos 镜像里没有 |
| `schema/nacos-pg.sql` | 官方插件附带的 PG 建表脚本（13 张表 + 默认管理员 `nacos`/`nacos`） |
| `pg-plugin/` | 3.0.0 回移版的源码与 pom（官方 3.1.x 插件不需要改源码，直接用官方仓库编） |
| `build-pg-plugin.sh` | 一键编译（默认编官方 3.1.x，`--30` 编 3.0.0 回移版） |
| `run-standalone.sh` | 本机（192.168.32.128）单节点启停脚本 |

部署文档：`docs/Nacos3.1.2单机部署.md`、`docs/Nacos3.1.2三节点集群部署.md`。

## 为什么要自己编译插件

`nacos-server:v3.1.2` 内置的 `nacos-datasource-plugin-3.1.2.jar` 里只有 mysql / derby
两套 Mapper 实现（3.0.0 同理）。直接改 `db.url.0` 指向 PostgreSQL 会失败：

```
[MapperManager] Failed to find the datasource,dataSource:postgresql
```

官方插件仓库 `nacos-group/nacos-plugin`：

- tag `3.1.x` / `3.1.x.1` / `3.1.x.2` 里有 `nacos-postgresql-datasource-plugin-ext`
  —— **就是给 3.1.x 用的官方 PG 实现**；
- 但**没有发布到 Maven 中央仓库**（中央仓库只有 `com.alibaba.nacos:nacos-datasource-plugin` 这个 API 包）；
- 也**没有 3.0.x tag**（3.0.0 想要 PG 只能自己回移）。

## 两个插件的差别

| 版本 | 来源 | 适配 |
| --- | --- | --- |
| **3.1.x**（推荐） | 官方仓库 tag `3.1.x.2` 原样编译 | 无需改动源码；依赖 `nacos-datasource-plugin:3.1.1` / `nacos-common:3.1.1` |
| 3.0.0 | 把 3.1.x 的实现回移到 3.0.0 API | ① 编译依赖降到 3.0.0；② `ConfigTagsRelationMapperByPostgresql` 里 3.1.x 用的 `WhereBuilder.startParentheses()/endParentheses()` 在 3.0.0 没有，且 3.0.0 的 `WhereBuilder.limit()` 会渲染成 MySQL 的 `LIMIT offset,size`，该方法改为手写 PG 语法 |

> `Mapper` / `AbstractMapper` 接口在 3.0.0 与 3.1.1 之间**完全一致**（方法逐个比对过），
> 所以 3.1.x 的插件能直接跑在 3.0.0 上，只差上面那两处。

## 重新编译

```bash
./scripts/nacos/build-pg-plugin.sh        # 官方 3.1.x 插件
./scripts/nacos/build-pg-plugin.sh --30   # 3.0.0 回移版
```

构建在 `maven:3.9-eclipse-temurin-17` 容器里进行，宿主机不需要装 JDK/Maven；
官方插件仓库会被浅克隆到 `/tmp/nacos-plugin-build`。
