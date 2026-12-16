# Nacos 3.1.2 单机部署（Docker + PostgreSQL）

> 适用范围：测试机 / 开发环境单机部署。生产集群见
> [Nacos3.1.2三节点集群部署.md](./Nacos3.1.2三节点集群部署.md)。
>
> 部署方式：`docker run -itd nacos/nacos-server:v3.1.2`，配置中心与注册中心都落到
> **PostgreSQL**。本地就用单机（`MODE=standalone`）。

---

## 0. 三个必须先知道的结论

| 事项 | 结论 |
| --- | --- |
| Nacos 3.1.2 官方支持 PostgreSQL 吗？ | **仍然不支持**。3.1.2 镜像内置的 `nacos-datasource-plugin-3.1.2.jar` 里只有 **mysql / derby** 两套 Mapper 实现，直接把 `db.url.0` 指向 PG 会启动失败：`[MapperManager] Failed to find the datasource,dataSource:postgresql`。**必须挂 PG 数据源插件。** |
| 插件从哪来？ | 官方插件仓库 `nacos-group/nacos-plugin` 的 **`3.1.x` 分支**里就有 `nacos-postgresql-datasource-plugin-ext`（专门给 3.1.x 用的官方实现）。本仓库已编译好并放在 `scripts/nacos/plugins/`，直接下载分发即可（见 §3）。 |
| 从 Nacos 2.3 升到 3.1.2，应用侧要改吗？ | **基本不用改，零代码改动**。auth-all（`nacos-client 2.2.0` + `spring-cloud-starter-alibaba-nacos-config 2021.0.5.0`）实测：配置拉取 / 变更监听 / 服务注册 / 服务发现 / 应用启动全部正常（见 §7）。只有**控制台 v1 管理接口**在 3.x 被移除，需要换成 v3。 |

---

## 1. 环境要求

| 项 | 要求 |
| --- | --- |
| Docker | 20.10+（`docker version` 可用） |
| PostgreSQL | 12+（本地实测 14.24） |
| 内存 | 单节点 ≥ 2G，JVM 建议 `-Xms512m -Xmx512m -Xmn256m` |
| 端口 | `8848` 主服务（HTTP / v1 API）、`9848` gRPC（客户端）、`8080` 控制台 |

Nacos 3.x 的端口与 2.x 不完全一样：

- `8848` 主端口，v1 配置/注册 API 都在这里；
- `9848` gRPC 端口（客户端长连接 / 配置监听走这个端口）；
- `8080` **控制台**（2.x 的控制台在 8848，3.0 拆成了独立 console 应用）。

---

## 2. 准备 PostgreSQL

### 2.1 建库

```bash
export PGPASSWORD='<PG 密码>'
psql -h <PG_HOST> -U postgres -c "CREATE DATABASE nacos_config;"
```

### 2.2 建表（必须手工执行）

Nacos 3.x **不会自动建表**。用官方 PG 数据源插件附带的建表脚本：

```bash
psql -h <PG_HOST> -U postgres -d nacos_config -v ON_ERROR_STOP=1 \
  -f scripts/nacos/schema/nacos-pg.sql
```

该脚本会建 13 张表（`config_info` / `config_info_aggr` / `config_info_beta` /
`config_info_gray` / `config_info_tag` / `config_tags_relation` / `group_capacity` /
`his_config_info` / `permissions` / `roles` / `tenant_capacity` / `tenant_info` / `users`），
并写入默认管理员 `nacos` / `nacos`（bcrypt，角色 `ROLE_ADMIN`）。

> 脚本可重复执行（内部是 `DROP TABLE IF EXISTS` + `CREATE`），
> 但**会清空已有配置**，生产上升级前请先备份。

校验：

```bash
psql -h <PG_HOST> -U postgres -d nacos_config -c "\dt"     # 应有 13 张表
psql -h <PG_HOST> -U postgres -d nacos_config -c "select username, enabled from users;"
```

---

## 3. 准备插件（PostgreSQL 数据源 + JDBC 驱动）

Nacos 镜像里没有 PG 驱动，也没有 PG 数据源实现。本仓库已备好（**随文档一起分发**）：

```
scripts/nacos/plugins/nacos-postgresql-datasource-plugin-3.1.x.jar   # 官方 3.1.x 的 PG 数据源插件
scripts/nacos/plugins/postgresql-42.7.3.jar                          # PG JDBC 驱动
```

镜像的启动脚本固定带 `-Dloader.path=/home/nacos/plugins,...`，把这两个 jar 放进该目录即可被加载。

分发到目标机器：

```bash
for ip in 10.18.251.39 10.18.251.40 10.18.251.41; do
  scp scripts/nacos/plugins/nacos-postgresql-datasource-plugin-3.1.x.jar \
      scripts/nacos/plugins/postgresql-42.7.3.jar \
      root@$ip:/opt/nacos/plugins/
done
```

需要自己重编时：

```bash
./scripts/nacos/build-pg-plugin.sh      # 用 maven 容器构建官方 3.1.x 插件
```

> 插件来历、3.0.0 的差异见 [scripts/nacos/README.md](../scripts/nacos/README.md)。

---

## 4. 启动命令（单机）

```bash
docker run -itd --name nacos \
  -p 8848:8848 \
  -p 9848:9848 \
  -p 8080:8080 \
  -v /opt/nacos/plugins:/home/nacos/plugins \
  -e MODE=standalone \
  -e SPRING_DATASOURCE_PLATFORM=postgresql \
  -e NACOS_AUTH_ENABLE=false \
  -e NACOS_AUTH_TOKEN="SecretKey012345678901234567890123456789012345678901234567890123456789" \
  -e NACOS_AUTH_IDENTITY_KEY=serverIdentity \
  -e NACOS_AUTH_IDENTITY_VALUE=security \
  -e JAVA_OPT_EXT="--db.num=1 \
      --db.url.0=jdbc:postgresql://<PG_HOST>:5432/nacos_config?currentSchema=public \
      --db.user.0=postgres \
      --db.password.0=<PG 密码> \
      --db.pool.config.driverClassName=org.postgresql.Driver \
      --spring.sql.init.mode=never \
      --nacos.core.api.compatibility.console.enabled=true" \
  -e JVM_XMS=512m -e JVM_XMX=512m -e JVM_XMN=256m \
  nacos/nacos-server:v3.1.2
```

### 参数逐条解释

| 参数 | 作用 | 不配的后果 |
| --- | --- | --- |
| `SPRING_DATASOURCE_PLATFORM=postgresql` | 告诉 Nacos 走**外部存储** | 留空会退回内嵌 Derby，日志变成 `started ... with embedded storage`，配置全部不落 PG |
| `JAVA_OPT_EXT="--db.url.0=..."` | 指定 PG 连接串 | 用默认的 MySQL 连接串 → 连 MySQL 失败 |
| `--db.pool.config.driverClassName=org.postgresql.Driver` | 驱动类 | 默认是 MySQL 驱动 |
| `--spring.sql.init.mode=never` | 禁止自动执行 schema 脚本 | Nacos 会尝试跑 MySQL 建表脚本，在 PG 上报错 |
| `--nacos.core.api.compatibility.console.enabled=true` | 保留 v1 控制台接口 | 默认 v1 配置列表接口返回 `410 Gone`（详见 §6） |
| `NACOS_AUTH_TOKEN` / `NACOS_AUTH_IDENTITY_KEY` / `NACOS_AUTH_IDENTITY_VALUE` | 鉴权密钥 | **即使 `NACOS_AUTH_ENABLE=false` 也必填**，缺失时启动脚本直接 `exit 255` |
| `NACOS_AUTH_ENABLE=false` | 关闭服务端鉴权（客户端配置/注册接口免鉴权） | 控制台仍然要登录 |

> ⚠️ `JAVA_OPT_EXT` 里的参数**必须是 `--key=value` 形式，不能写 `-Dkey=value`**。
> 镜像的启动脚本把 `JAVA_OPT_EXT` 追加在 `-jar nacos-server.jar` 之后，
> `-D` 形式会被当成普通程序参数传给 Spring Boot 而不是 JVM 系统属性，结果是数据库配置根本没生效。

---

## 5. 启动校验

### 5.1 日志

```bash
docker logs nacos 2>&1 | grep -E "Nacos started|Console started"
```

期望输出：

```
Nacos started successfully in stand alone mode with external storage in 11923 ms
Nacos Console started successfully in 1150 ms
```

**必须是 `external storage`**，出现 `embedded storage` 说明 §4 的参数没生效。

PG mapper 是否加载成功（在容器内的日志里，docker logs 看不到）：

```bash
docker exec nacos grep "datasource(postgresql)" /home/nacos/logs/nacos.log | head
```

期望看到 10 行 `[MapperManager] Load Mapper(...) datasource(postgresql) tableName(...) successfully.`

### 5.2 API

```bash
# 写配置
curl -s -X POST "http://127.0.0.1:8848/nacos/v1/cs/configs" \
  --data-urlencode "dataId=hello.yaml" \
  --data-urlencode "group=DEFAULT_GROUP" \
  --data-urlencode "tenant=st-observable" \
  --data-urlencode "content=hello-nacos3"

# 读配置（带上命名空间 id）
curl -s "http://127.0.0.1:8848/nacos/v1/cs/configs?dataId=hello.yaml&group=DEFAULT_GROUP&tenant=st-observable"
# → hello-nacos3
```

> 写入是异步落库的（配置先经 raft 提交，再由 dump 任务刷进 PG），
> **写完立刻读会返回 `config data not exist`，1~2 秒后才可读**。
> 这是 Nacos 的正常行为（2.x 同样如此），不是 PG 插件的问题；写后校验要带一次重试。

### 5.3 确认真的落在 PG 里

```bash
PGPASSWORD='<PG 密码>' psql -h <PG_HOST> -U postgres -d nacos_config \
  -c "select id, data_id, group_id, tenant_id, content from config_info order by id;"
```

### 5.4 控制台

浏览器打开 `http://<主机IP>:8080/`，默认账号密码 `nacos` / `nacos`。

登录接口（控制台自己的 v3 接口，注意**控制台端口是 8080，不是 8848**）：

```bash
curl -s -X POST "http://127.0.0.1:8080/v3/auth/user/login" \
  -d "username=nacos&password=nacos"
# → {"accessToken":"...","tokenTtl":18000,"globalAdmin":true,"username":"nacos"}

# 带 token 查命名空间
curl -s -H "accessToken:<token>" "http://127.0.0.1:8080/v3/console/core/namespace/list"
```

---

## 6. 常见坑

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 启动脚本 `exit 255`，日志 `env NACOS_AUTH_TOKEN must be set with Base64 String.` | 镜像**强制**要求 token/identity，关闭鉴权也不例外 | 照样传 `NACOS_AUTH_TOKEN`、`NACOS_AUTH_IDENTITY_KEY`、`NACOS_AUTH_IDENTITY_VALUE` |
| `[MapperManager] Failed to find the datasource,dataSource:postgresql` | 没挂 PG 数据源插件 | 把 `nacos-postgresql-datasource-plugin-3.1.x.jar` 放进 `/home/nacos/plugins` |
| `[migrate] config_info namespace migrate pre check failed` | 没建表 | 执行 §2.2 的 `nacos-pg.sql` |
| 日志是 `embedded storage` | `SPRING_DATASOURCE_PLATFORM` 没设 | 设为 `postgresql` |
| 数据库配置不生效，连的还是 MySQL | `JAVA_OPT_EXT` 里写成了 `-Dkey=value` | 改成 `--key=value` |
| v1 配置列表接口返回 `410 Gone` | Nacos 3 把控制台接口迁到 v3 | 加 `--nacos.core.api.compatibility.console.enabled=true`，或直接用 v3 接口 |
| v1 命名空间/服务状态/健康检查接口返回 `404` | 这些控制面接口在 3.x 已被**移除**（不是废弃） | 改用 v3：`/v3/console/core/namespace/list`、`/v3/console/server/state` |
| v1 数据面接口（`/v1/cs/*`、`/v1/ns/*`）正常 | 这部分**没有**被废弃 | 客户端（nacos-client 2.x）不受影响 |
| 读配置返回 `config data not exist` | `tenant` 参数与命名空间 ID 不一致 | 读写都带上命名空间 ID（如 `st-observable`）；`public` 命名空间用 `tenant=public` |
| 控制台日志刷 `No static resource runners/tasks/claim` | 3.0 控制台前端轮询了一个本版本没有的接口 | 无害，不影响功能 |
| 容器起不来：`Bind for 0.0.0.0:8080 failed` | 宿主机 8080 被占用 | 换端口，例如 `-p 8090:8080` |

---

## 7. 从 Nacos 2.3 升到 3.1.2：应用侧要改什么

**结论：应用代码不用改。** 以 auth-all 为例（`nacos-client 2.2.0` +
`spring-cloud-starter-alibaba-nacos-config 2021.0.5.0`），对着本机 Nacos 3.1.2 + PG 实测：

| 能力 | 结果 |
| --- | --- |
| 拉取配置 `application.yaml`（group `auth-all`）、`auth.yaml` | ✅ `Located property source: [bootstrapProperties-application.yaml,auth-all]` |
| 配置变更监听（长轮询） | ✅ `[Nacos Config] Listening config: dataId=application.yaml, group=auth-all` |
| 服务注册 | ✅ 实例出现在 `st-observable` 命名空间，`healthyInstanceCount: 1` |
| 服务发现 | ✅ `GET /nacos/v1/ns/instance/list?serviceName=auth` 返回实例 |
| 应用启动 | ✅ `Started AuthApplication in 10.377 seconds` |

**唯一需要改的是「运维脚本 / 巡检脚本」**：如果脚本调的是 v1 控制台接口
（`/nacos/v1/console/namespaces`、`/nacos/v1/console/server/state`、
`/nacos/v1/console/health/readiness`），在 3.x 已经 **404**，要换成 v3 接口
（`/nacos/v3/console/core/namespace/list`、`/nacos/v3/console/server/state`），
或者在启动参数里加 `--nacos.core.api.compatibility.console.enabled=true` 保留一部分 v1 接口。

客户端配置（`auth-all/starter/src/main/resources/bootstrap.yml`）**不用改**：

```yaml
auth:
  nacos:
    server-addr: ${CONFIG_NACOS_SERVER_ADDR:192.168.32.128:8848}
    username: ${CONFIG_NACOS_USERNAME:nacos}
    password: ${CONFIG_NACOS_PASSWORD:nacos}
    namespace: ${CONFIG_NACOS_NAMESPACE:st-observable}
```

**注意事项**

1. `spring.cloud.nacos.config.enabled=true` 时，命名空间里必须已经存在对应配置，
   否则日志是 `Ignore the empty nacos configuration and get it based on dataId[auth] & group[DEFAULT_GROUP]`
   —— 说明只查了默认的 `auth.yaml`，扩展配置 `application.yaml` 没加载上。
2. 如果应用用 `--spring.config.location=file:xxx.yaml` 启动，bootstrap 上下文可能读不到
   jar 内的 `bootstrap.yml`，要显式指定：
   `--spring.cloud.bootstrap.location=file:/path/to/config/bootstrap.yml`，
   否则 `spring.application.name` 为空，会去请求 `null.properties`。
3. 命名空间语义：3.x 里 `public` 是默认命名空间 id（v1 API 读写要用 `tenant=public`），
   自定义命名空间仍然用命名空间 id 当 tenant。
4. 本地开发如果不需要 Nacos，按 `scripts_dir/start-auth-all.sh` 的方式关掉即可：
   `--spring.cloud.nacos.config.enabled=false --spring.cloud.nacos.discovery.enabled=false`。

---

## 8. 本机（开发环境）现状与一键脚本

本机就按**单机**跑着（`MODE=standalone`），PG 用同一台机器的 MySQL 协议端点：

| 项 | 值 |
| --- | --- |
| 容器 | `star-nacos`（`nacos/nacos-server:v3.1.2`） |
| 端口 | 8848 主 / 9848 gRPC / 控制台 8090→8080 |
| 存储 | PostgreSQL `192.168.32.128:5432/nacos_config` |
| 插件 | `scripts/nacos/plugins/`（官方 3.1.x PG 插件 + PG 驱动） |
| 命名空间 | `st-observable`（auth-all 的配置就放这里） |
| 控制台 | http://192.168.32.128:8090/　`nacos` / `nacos` |

启停：

```bash
./scripts/nacos/run-standalone.sh            # 启动
./scripts/nacos/run-standalone.sh restart   # 重启
./scripts/nacos/run-standalone.sh stop      # 停止
```

> 集群形态（3 节点）在本地也验证过，见
> [Nacos3.1.2三节点集群部署.md](./Nacos3.1.2三节点集群部署.md) §8。

## 9. 运维

```bash
# 启动 / 停止
docker start nacos
docker stop nacos
docker rm -f nacos

# 日志
docker logs -f nacos
docker exec nacos tail -f /home/nacos/logs/nacos.log

# 改配置后热生效（Nacos 会主动推送）
curl -s -X POST "http://127.0.0.1:8848/nacos/v1/cs/configs" \
  --data-urlencode "dataId=hello.yaml" \
  --data-urlencode "group=DEFAULT_GROUP" \
  --data-urlencode "tenant=st-observable" \
  --data-urlencode "content=新内容"

# 备份 = 备份 PG 库
PGPASSWORD='<PG 密码>' pg_dump -h <PG_HOST> -U postgres -d nacos_config -Fc -f nacos_config_$(date +%F).dump
```

数据全部在 PG，**容器删了数据不会丢**；但插件 jar 在 `/home/nacos/plugins`，
重建容器时要把这个目录挂回去（§4 的 `-v` 参数）。

---

## 附：3.0.0 与 3.1.2 的插件差异

| 版本 | PG 插件来源 | 说明 |
| --- | --- | --- |
| 3.1.x | 官方 `nacos-group/nacos-plugin` 的 `3.1.x` 分支 | **直接可用**，本仓库已编好：`nacos-postgresql-datasource-plugin-3.1.x.jar` |
| 3.0.0 | 官方插件仓库**没有** 3.0.x tag | 本仓库把 3.1.x 的实现回移并适配到 3.0.0 的 API（`WhereBuilder` 括号分组 + PG 版 LIMIT），产物 `nacos-postgresql-datasource-plugin-3.0.0.jar` |

新部署一律用 **3.1.2 + 官方 3.1.x 插件**。
