/opt/nacos/conf/application.properties

10.128.251.39>>>
# ================= 集群 & 节点基础 =================
nacos.standalone=false
nacos.server.ip=10.128.251.39
nacos.inetutils.ip-address=10.128.251.39

# ================= 集群成员（三节点必须完全一致）=================
nacos.member.list=10.128.251.39:8848?raft_port=9849,10.128.251.40:8848?raft_port=9849,10.128.251.41:8848?raft_port=9849

# ================= PostgreSQL 数据源 =================
# 指定数据库类型（关键：否则会回退 Derby）
spring.sql.init.platform=postgresql

# 连接信息（Nacos 3.0 新键）
nacos.plugin.datasource.db.num=1
nacos.plugin.datasource.db.url.0=jdbc:postgresql://<PG_HOST>:5432/nacos?currentSchema=public&connectTimeout=1000&socketTimeout=3000&reWriteBatchedInserts=true
nacos.plugin.datasource.db.user=nacos
nacos.plugin.datasource.db.password=<PG_PASSWORD>

# ================= 鉴权（3.0 必填，缺一不可启动）=================
nacos.core.auth.enabled=true
nacos.core.auth.system.type=nacos
nacos.core.auth.plugin.nacos.token.secret.key=TmFjb3MzUHJvZDIwMjRTZWNyZXRLZXlWYWx1ZTEyMzQ=
nacos.core.auth.server.identity.key=nacos-prod-identity-key
nacos.core.auth.server.identity.value=nacos-prod-identity-value-2024-xy7z

# ================= 端口 =================
# 控制台 UI 端口（3.0 已从 8848 分离到 8080）
nacos.console.port=8080
# 主端口默认 8848，gRPC 默认 9848，Raft 默认 9849
nacos.core.protocol.raft.port=9849


docker run -d --name nacos-39 --restart=always \
  -e MODE=cluster \
  -v /opt/nacos/conf/application.properties:/home/nacos/conf/application.properties:ro \
  -p 8848:8848 \
  -p 9848:9848 \
  -p 9849:9849 \
  -p 8080:8080 \
  nacos/nacos-server:v3.0.0
  
  
  
docker run -d --name nacos-40 --restart=always \
  -e MODE=cluster \
  -v /opt/nacos/conf/application.properties:/home/nacos/conf/application.properties:ro \
  -p 8848:8848 \
  -p 9848:9848 \
  -p 9849:9849 \
  -p 8080:8080 \
  nacos/nacos-server:v3.0.0
  
docker run -d --name nacos-41 --restart=always \
  -e MODE=cluster \
  -v /opt/nacos/conf/application.properties:/home/nacos/conf/application.properties:ro \
  -p 8848:8848 \
  -p 9848:9848 \
  -p 9849:9849 \
  -p 8080:8080 \
  nacos/nacos-server:v3.0.0
  
  
curl -s "http://10.128.251.39:8848/nacos/v1/ns/operator/servers" | jq

curl -s "http://10.128.251.39:8848/nacos/v1/ns/raft/state" | jq

http://10.128.251.39:8080/index.html


单机版本
# ========== 单机模式（关键）==========
nacos.standalone=true

# ========== PostgreSQL 数据源（关键）==========
spring.sql.init.platform=postgresql
nacos.plugin.datasource.db.num=1
nacos.plugin.datasource.db.url.0=jdbc:postgresql://<PG_HOST>:5432/nacos?currentSchema=public&connectTimeout=1000&socketTimeout=3000
nacos.plugin.datasource.db.user=nacos
nacos.plugin.datasource.db.password=<PG_PASSWORD>

# ⚠️ 3.0 必填：指定 PostgreSQL 驱动，否则回落到 MySQL 驱动导致启动失败
nacos.plugin.datasource.db.pool.config.driver-class-name=org.postgresql.Driver

# ========== 鉴权（3.0 必填，与集群模式一致）==========
nacos.core.auth.enabled=true
nacos.core.auth.system.type=nacos
nacos.core.auth.plugin.nacos.token.secret.key=TmFjb3MzUHJvZDIwMjRTZWNyZXRLZXlWYWx1ZTEyMzQ=
nacos.core.auth.server.identity.key=nacos-prod-identity-key
nacos.core.auth.server.identity.value=nacos-prod-identity-value-2024-xy7z

# ========== 端口 ==========
nacos.console.port=8080



docker run -d --name nacos-standalone --restart=always \
  -e MODE=standalone \
  -v /opt/nacos/conf/application.properties:/home/nacos/conf/application.properties:ro \
  -p 8080:8080 \
  -p 8848:8848 \
  -p 9848:9848 \
  nacos/nacos-server:v3.0.0
  
  curl -s "http://10.128.251.39:8848/nacos/v1/ns/operator/servers" | jq
  
  
  
  
