# Nacos 3.1.2 三节点集群部署（Docker + PostgreSQL）

> 目标机器：`10.18.251.39`、`10.18.251.40`、`10.18.251.41`
> （早前需求里写过 `10.128.251.39-41`，网段以现场实际为准，下文命令里替换成真实 IP 即可。）
>
> 部署方式：`docker run -itd nacos/nacos-server:v3.1.2`，`MODE=cluster`，
> 配置中心与注册中心都落到 **PostgreSQL**。
>
> 本机只需要单机，见 [Nacos3.1.2单机部署.md](./Nacos3.1.2单机部署.md)；本文只讲集群差异。

---

## 0. 结论速览

| 事项 | 结论 |
| --- | --- |
| 3.1.2 内置 PG 了吗？ | **没有**。镜像里只有 mysql/derby，PG 数据源插件要单独挂（官方 3.1.x 插件，jar 已随仓库提供）。 |
| 应用侧（2.3 → 3.1.2）要改吗？ | **不用改代码**。auth-all（nacos-client 2.2.0）实测配置拉取/监听、服务注册/发现、启动全部正常；只有运维脚本用的 v1 控制面接口要换 v3。详见单机文档 §7。 |
| 三个节点共用一个 PG 库吗？ | **是**。表结构只需初始化一次，三节点连同一个库。 |
| 插件要在三台机器都挂吗？ | **是**。少一台那个节点就会退回内嵌 Derby 或直接起不来。 |

---

## 1. 拓扑与端口

```
                        ┌──────────────────────────────┐
                        │   PostgreSQL（外部存储）      │
                        │   <PG_HOST>:5432/nacos_config│
                        └──────────────────────────────┘
                          ▲            ▲            ▲
              ┌───────────┘            │            └───────────┐
              │                        │                        │
   ┌──────────┴─────────┐   ┌────────┴────────┐   ┌────────────┴────────┐
   │ 10.18.251.39        │   │ 10.18.251.40    │   │ 10.18.251.41        │
   │ Nacos node-1        │   │ Nacos node-2    │   │ Nacos node-3        │
   │ 8848 主 / 9848 gRPC │   │ 同上             │   │ 同上                 │
   │ 7848 raft / 8080 控制台│  │                 │   │                      │
   └─────────────────────┘   └─────────────────┘   └─────────────────────┘
```

每台机器需要放行的端口：

| 端口 | 用途 | 谁访问 |
| --- | --- | --- |
| 8848 | 主服务（HTTP / v1 配置、注册 API） | 客户端、其它节点、LB |
| 9848 | gRPC（客户端长连接、配置监听） | 客户端、LB |
| 9849 | gRPC 节点间通信 | 其它节点 |
| 7848 | raft（配置集群一致性） | 其它节点 |
| 8080 | 控制台 | 运维 |

> raft 端口 = 主端口 − 1000（3.x 新增，3.1.2 实测 `raftPort: 7848`），
> 节点间必须互通，主端口改了就同步改。
>
> 3.1.2 的控制台是**独立应用**，每个节点各有一个（8080），不是共享的一个页面；
> 访问任意一个节点的 8080 都能看到全集群数据。

---

## 2. 前置准备（三台机器都要做）

### 2.1 PostgreSQL（只建一次，三节点共用同一个库）

```bash
export PGPASSWORD='<PG 密码>'
psql -h <PG_HOST> -U postgres -c "CREATE DATABASE nacos_config;"
psql -h <PG_HOST> -U postgres -d nacos_config -v ON_ERROR_STOP=1 \
  -f scripts/nacos/schema/nacos-pg.sql
```

Nacos 3.x **不会自动建表**，且集群模式下三个节点共用一份表结构，建表只需执行一次。
脚本可重复执行（内部 `DROP TABLE IF EXISTS` + `CREATE`），但**会清空已有配置**，
生产上升级前请先 `pg_dump` 备份。

校验：

```bash
psql -h <PG_HOST> -U postgres -d nacos_config -c "\dt"   # 13 张表
```

### 2.2 插件分发（三台机器都要做）

3.1.2 镜像内置的数据源插件只有 mysql/derby，PG 要单独挂插件 + 驱动：

```bash
# 物料（仓库里已带）
ls scripts/nacos/plugins/
# nacos-postgresql-datasource-plugin-3.1.x.jar   官方 3.1.x 的 PG 数据源插件
# postgresql-42.7.3.jar                          PG JDBC 驱动

# 分发到三台机器
for ip in 10.18.251.39 10.18.251.40 10.18.251.41; do
  scp scripts/nacos/plugins/nacos-postgresql-datasource-plugin-3.1.x.jar \
      scripts/nacos/plugins/postgresql-42.7.3.jar \
      root@$ip:/opt/nacos/plugins/
done
```

需要重编：`./scripts/nacos/build-pg-plugin.sh`。

> 少了插件，节点会报
> `[MapperManager] Failed to find the datasource,dataSource:postgresql`。

---

## 3. 启动（三台机器各执行一条）

### 3.1 node-1（10.18.251.39）

```bash
docker run -itd --name nacos-1 \
  -p 8848:8848 -p 9848:9848 -p 8080:8080 \
  -v /opt/nacos/plugins:/home/nacos/plugins \
  -e MODE=cluster \
  -e SPRING_DATASOURCE_PLATFORM=postgresql \
  -e "NACOS_SERVERS=10.18.251.39:8848 10.18.251.40:8848 10.18.251.41:8848" \
  -e NACOS_AUTH_ENABLE=false \
  -e "NACOS_AUTH_TOKEN=SecretKey012345678901234567890123456789012345678901234567890123456789" \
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

### 3.2 node-2（10.18.251.40）

```bash
docker run -itd --name nacos-2 \
  -p 8848:8848 -p 9848:9848 -p 8080:8080 \
  -v /opt/nacos/plugins:/home/nacos/plugins \
  -e MODE=cluster \
  -e SPRING_DATASOURCE_PLATFORM=postgresql \
  -e "NACOS_SERVERS=10.18.251.39:8848 10.18.251.40:8848 10.18.251.41:8848" \
  ...（其余参数与 node-1 完全相同）...
  nacos/nacos-server:v3.1.2
```

### 3.3 node-3（10.18.251.41）

```bash
docker run -itd --name nacos-3 \
  -p 8848:8848 -p 9848:9848 -p 8080:8080 \
  -v /opt/nacos/plugins:/home/nacos/plugins \
  -e MODE=cluster \
  -e SPRING_DATASOURCE_PLATFORM=postgresql \
  -e "NACOS_SERVERS=10.18.251.39:8848 10.18.251.40:8848 10.18.251.41:8848" \
  ...（其余参数与 node-1 完全相同）...
  nacos/nacos-server:v3.1.2
```

### 3.4 参数说明

| 参数 | 说明 |
| --- | --- |
| `MODE=cluster` | 集群模式 |
| `NACOS_SERVERS` | 节点列表，**必须是所有节点的完整列表**，用真实 IP + 主端口，空格分隔 |
| `SPRING_DATASOURCE_PLATFORM=postgresql` | 走外部存储；留空会退回内嵌 Derby |
| `JAVA_OPT_EXT` | PG 连接参数，注意是 `--key=value` 而不是 `-Dkey=value`（原因见单机文档 §6） |
| `NACOS_AUTH_TOKEN` / `NACOS_AUTH_IDENTITY_KEY` / `NACOS_AUTH_IDENTITY_VALUE` | 三个节点**必须完全一致**，否则节点间 gRPC 鉴权失败 |
| `-v /opt/nacos/plugins:/home/nacos/plugins` | 挂 PG 插件与驱动，**三个节点都要挂** |

---

## 4. 启动顺序与校验

### 4.1 启动

三台机器可以同时启动。节点会通过 raft 自行选主，通常 30~60 秒内完成。

```bash
docker logs -f nacos-1 2>&1 | grep -E "Nacos started|Console started"
```

期望：

```
Nacos started successfully in cluster mode with external storage in 25790 ms
Nacos Console started successfully in 644 ms
```

**必须是 `cluster mode` + `external storage`**。

### 4.2 集群成员校验

任选一个节点的控制台接口：

```bash
TOKEN=$(curl -s -X POST "http://10.18.251.39:8080/v3/auth/user/login" \
  -d "username=nacos&password=nacos" | python3 -c "import sys,json;print(json.load(sys.stdin)['accessToken'])")

curl -s -H "accessToken:$TOKEN" "http://10.18.251.39:8080/v3/console/core/cluster/nodes"
```

期望三个节点都是 `"state":"UP"`：

```json
{"code":0,"data":[
  {"ip":"10.18.251.39","port":8848,"state":"UP","extendInfo":{"version":"3.1.2","raftPort":7848}},
  {"ip":"10.18.251.40","port":8848,"state":"UP","extendInfo":{"version":"3.1.2","raftPort":7848}},
  {"ip":"10.18.251.41","port":8848,"state":"UP","extendInfo":{"version":"3.1.2","raftPort":7848}}
]}
```

### 4.3 配置同步校验（重点）

```bash
# 在 node-1 写
curl -s -X POST "http://10.18.251.39:8848/nacos/v1/cs/configs" \
  --data-urlencode "dataId=cluster-test.yaml" \
  --data-urlencode "group=DEFAULT_GROUP" \
  --data-urlencode "tenant=st-observable" \
  --data-urlencode "content=from-node-1"

# 在三个节点分别读，内容必须一致
for ip in 10.18.251.39 10.18.251.40 10.18.251.41; do
  printf "%s -> " $ip
  curl -s "http://$ip:8848/nacos/v1/cs/configs?dataId=cluster-test.yaml&group=DEFAULT_GROUP&tenant=st-observable"
  echo
done
```

> 写完 1~2 秒内读会返回 `config data not exist`（配置经 raft 提交后由 dump 任务刷进 PG，
> 是 Nacos 的正常行为），校验脚本要带一次重试再断言。

### 4.4 注册中心校验

```bash
# 客户端注册后
curl -s "http://10.18.251.39:8848/nacos/v1/ns/instance/list?serviceName=auth&namespaceId=st-observable"
```

### 4.5 数据库校验

```bash
PGPASSWORD='<PG 密码>' psql -h <PG_HOST> -U postgres -d nacos_config \
  -c "select id, data_id, group_id, tenant_id from config_info order by id desc limit 5;"
```

三个节点写的是**同一张表**，不存在副本。

---

## 5. 客户端接入（应用侧不用改代码）

从 Nacos 2.3 升到 3.1.2，**应用代码不需要任何改动**。auth-all（`nacos-client 2.2.0`）
对 3.1.2 实测：配置拉取 / 变更监听 / 服务注册 / 服务发现 / 应用启动全部正常。
详细清单见单机文档 §7。

### 5.1 直连某个节点

```yaml
auth:
  nacos:
    server-addr: ${CONFIG_NACOS_SERVER_ADDR:10.18.251.39:8848}
    username: ${CONFIG_NACOS_USERNAME:nacos}
    password: ${CONFIG_NACOS_PASSWORD:nacos}
    namespace: ${CONFIG_NACOS_NAMESPACE:st-observable}
```

### 5.2 负载均衡（推荐）

Nacos 客户端拿到的是节点列表，**自带重试**；但配置长轮询和 gRPC 在节点宕机时
切换不够快，建议在前面放一层 TCP 四层负载均衡（APISIX / Nginx stream / HAProxy），
把 8848 + 9848 一起转发：

```nginx
# Nginx stream 示例（8848 与 9848 必须同时转发）
upstream nacos_8848 { server 10.18.251.39:8848; server 10.18.251.40:8848; server 10.18.251.41:8848; }
upstream nacos_9848 { server 10.18.251.39:9848; server 10.18.251.40:9848; server 10.18.251.41:9848; }

server { listen 8848; proxy_pass nacos_8848; }
server { listen 9848; proxy_pass nacos_9848; }
```

本项目的网关是 APISIX（见 [api-gateway说明.md](./api-gateway说明.md)），
在其 stream 路由里加 8848/9848 两个端口即可。

---

## 6. 故障排查

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 日志 `with embedded storage` | `SPRING_DATASOURCE_PLATFORM` 没设 | 设为 `postgresql` 后重启 |
| `Failed to connect server, after trying N times` / `Connection refused` | 节点间端口不通，或 `NACOS_SERVERS` 里的端口与节点实际主端口不一致 | 检查 8848/9849/7848 的防火墙与 `NACOS_SERVERS` |
| `Fail to connect server ... nacos-3:9851` | 某节点主端口不是 8848，而 raft/gRPC 端口按 `主端口±1000` 推算 | 统一用默认 8848；确需改端口时三个节点的 `NACOS_APPLICATION_PORT` 与 `NACOS_SERVERS` 要同步 |
| `[MapperManager] Failed to find the datasource,dataSource:postgresql` | 没挂 PG 插件 | 三台机器都要 `-v /opt/nacos/plugins:/home/nacos/plugins` |
| `[migrate] config_info namespace migrate pre check failed` | 没建表 | 执行 `nacos-pg.sql`（只需一次） |
| 节点列表里某节点不是 UP | 该节点没起来 / token 与 identity 值和其它节点不一致 / 节点时间偏差过大 | 三台机器的 `NACOS_AUTH_TOKEN`、`NACOS_AUTH_IDENTITY_KEY`、`NACOS_AUTH_IDENTITY_VALUE` 必须一致；同步 NTP |
| v1 控制面接口 404 | 3.x 已移除这些接口 | 换 v3 接口（见单机文档 §7） |
| 客户端能读配置但收不到变更通知 | 只转发了 8848 没转发 9848 | gRPC 端口也要进 LB |
| 容器起不来 `Bind for 0.0.0.0:8080 failed` | 8080 被占 | 换 `-p 8090:8080` |

---

## 7. 运维

### 7.1 滚动重启（逐台，别同时重启）

```bash
ssh root@10.18.251.40 "docker restart nacos-2"
# 等该节点在控制台重新变成 UP，再动下一台
```

### 7.2 备份

数据全在 PG，备份 PG 即可：

```bash
PGPASSWORD='<PG 密码>' pg_dump -h <PG_HOST> -U postgres -d nacos_config -Fc \
  -f nacos_config_$(date +%F).dump
```

### 7.3 容器重建

```bash
# 1. 先删旧容器（数据在 PG，不会丢）
docker rm -f nacos-1
# 2. 用 §3 的命令重新 docker run
# 3. 确认 /opt/nacos/plugins 下两个 jar 还在
```

### 7.4 升级

1. 先备份 PG；
2. 逐台 `docker rm` + 用新镜像 tag 重新 `docker run`；
3. 每台起来、状态 UP 之后再动下一台。

---

## 8. 已验证的部署形态

本文的集群形态已在本地用 3 个容器完整跑通（端口 8848/8849/8850、PG 用同一个库、镜像 3.1.2）：

- 三个节点均 `Nacos started successfully in cluster mode with external storage`；
- 控制台 `cluster/nodes` 返回三个成员且全部 `UP`（version 3.1.2）；
- node-1 写入的配置在 node-2、node-3 都能读到；
- 客户端（nacos-client 2.2.0）注册的服务在三个节点都能查到。

单机形态同样验证过：Nacos 3.1.2 + PostgreSQL + auth-all 全链路通过。
