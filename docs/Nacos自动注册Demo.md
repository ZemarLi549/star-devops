# Nacos 自动注册 Demo（Java / Go / Python）

> 配套文档：`docs/Nacos3.1.2单机部署.md`（Nacos 怎么起）、`docs/APISIX网关部署.md`（网关怎么用注册中心做上游发现）
>
> 本仓库里已经落地的实现：
> - Java：`auth-all`（Spring Cloud Alibaba）→ `scripts_dir/start-auth-all.sh`
> - Python：CMDB / AI 底座 / 人效 → `scripts/python/nacos_register.py` + 各服务的 `nacos_client.py`
> - Go：demo 在 `scripts/nacos/demos/go-register/`（本仓库生产服务里还没有 Go 服务）

---

## 0. 先说清楚：Nacos 是两件事

| 角色 | 干什么 | 本项目怎么用 | 谁在用 |
|---|---|---|---|
| **配置中心**（Config） | 服务的配置文件放 Nacos，改完刷新即生效，不用改各机器上的文件 | 命名空间 `st-observable`，每个服务一个 group，dataId 固定 `application.yaml` | auth-all（Java，SDK）、三个 Python 服务（自研读取器） |
| **注册中心**（Naming） | 服务把自己的 IP:Port 注册上来，谁要调用就按服务名找 | 命名空间 `st-observable`，**注册组统一 `DEFAULT_GROUP`** | 四个服务全部注册；APISIX 后续用 `discovery_type: nacos` 按服务名取上游 |

> ⚠️ **group 有两个含义，别混**：
> - **配置 group**：每个服务一个（如 `auth-all` / `cps-cmdb-service`），决定读哪份配置；
> - **注册 group**：服务实例注册在哪个组，本项目**统一 DEFAULT_GROUP**，
>   这样网关侧 `discovery_args.group_name` 对所有服务能写同一个值。

### 本项目四个服务的坐标

| 服务 | 端口 | 配置（group / dataId） | 注册（serviceName / group） |
|---|---|---|---|
| auth-all | 9004 | `auth-all` / `application.yaml` | `auth` / `DEFAULT_GROUP` |
| CMDB 智能查询 | 9070 | `cps-cmdb-service` / `application.yaml` | `cps-cmdb-service` / `DEFAULT_GROUP` |
| AI 能力平台（底座+治理） | 9073 | `cps-ai-platform` / `application.yaml` | `cps-ai-platform` / `DEFAULT_GROUP` |
| AI 人效服务 | 9060 | `cps-ai-productivity-service` / `application.yaml` | `cps-ai-productivity-service` / `DEFAULT_GROUP` |

查看注册结果：

```bash
curl 'http://127.0.0.1:8848/nacos/v1/ns/instance/list?serviceName=cps-cmdb-service&groupName=DEFAULT_GROUP&namespaceId=st-observable'
```

查看配置：

```bash
curl 'http://127.0.0.1:8848/nacos/v1/cs/configs?dataId=application.yaml&group=cps-cmdb-service&tenant=st-observable'
```

发布/同步配置（本地文件 → Nacos）：

```bash
python3 scripts/nacos/publish_config.py            # 发布全部
python3 scripts/nacos/publish_config.py --show     # 只看 Nacos 里现在有什么
```

---

## 1. Java：Spring Cloud Alibaba（auth-all 的真实做法）

### 1.1 依赖

```xml
<dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
</dependency>
<!-- 配置中心还要这个 -->
<dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

> `spring-cloud-starter-bootstrap` **不能少** —— 少了它 `bootstrap.yml` 根本不会被加载。

### 1.2 bootstrap.yml

```yaml
auth:
  nacos:
    server-addr: ${CONFIG_NACOS_SERVER_ADDR:192.168.32.128:8848}
    username: ${CONFIG_NACOS_USERNAME:nacos}
    password: ${CONFIG_NACOS_PASSWORD:nacos}
    namespace: ${CONFIG_NACOS_NAMESPACE:st-observable}

spring:
  application:
    name: auth                      # ← 注册到 Nacos 的服务名就是它
  cloud:
    nacos:
      config:
        enabled: true
        server-addr: ${auth.nacos.server-addr}
        namespace: ${auth.nacos.namespace}
        file-extension: yaml
        extension-configs[0]:       # ← 本项目的主配置放这
          group: ${AUTH_NACOS_SERVER_GROUP:auth-all}
          data-id: application.yaml
          refresh: true
      discovery:
        enabled: true
        server-addr: ${auth.nacos.server-addr}
        namespace: ${auth.nacos.namespace}
```

### 1.3 启动（关键：别用 spring.config.location）

```bash
java -jar auth-all.jar \
  --spring.config.additional-location=file:./local-dev-application.yaml \
  --spring.cloud.nacos.config.enabled=true \
  --spring.cloud.nacos.discovery.enabled=true \
  --spring.cloud.nacos.discovery.fail-fast=false
```

> 🔴 **本项目最大的坑**：
> 用 `--spring.config.location=...` 会**替换**默认搜索路径，
> 于是部署目录里的 `config/bootstrap.yml` 读不到 → `spring.application.name` 丢失 →
> Nacos 注册时 serviceId 为空，日志里只有一句
> `No service to register for nacos client...`（而且没有任何报错，很容易误判成网络问题）。
>
> 正确做法：`--spring.config.additional-location=...`（**追加**而不是替换），
> 默认路径（`file:./config/bootstrap.yml`）照旧能读到，本地文件以更高优先级覆盖同名项。

### 1.4 验证

启动后日志里应该出现：

```
Located property source: [BootstrapPropertySource {name='bootstrapProperties-application.yaml,auth-all'}]
nacos registry, DEFAULT_GROUP auth 192.168.32.128:9004 register finished
```

---

## 2. Go：官方 SDK（nacos-sdk-go/v2）

代码在 `scripts/nacos/demos/go-register/main.go`，可直接跑：

```bash
cd scripts/nacos/demos/go-register
go mod tidy
NACOS_SERVER_ADDR=192.168.32.128:8848 go run . -name go-demo -port 9999
```

核心代码：

```go
import (
	"github.com/nacos-group/nacos-sdk-go/v2/clients"
	"github.com/nacos-group/nacos-sdk-go/v2/common/constant"
	"github.com/nacos-group/nacos-sdk-go/v2/vo"
)

clientConfig := constant.ClientConfig{
	NamespaceId:         "st-observable",
	TimeoutMs:           5000,
	NotLoadCacheAtStart: true,
	LogLevel:            "warn",
}
serverConfigs := []constant.ServerConfig{
	{IpAddr: "192.168.32.128", Port: 8848, ContextPath: "/nacos"},
}

namingClient, err := clients.NewNamingClient(vo.NacosClientParam{
	ClientConfig:  &clientConfig,
	ServerConfigs: serverConfigs,   // ← v2 里地址在这里，不在 ClientConfig 里
})

instance := vo.RegisterInstanceParam{
	Ip:          "192.168.32.128",
	Port:        9999,
	ServiceName: "go-demo",
	GroupName:   "DEFAULT_GROUP",
	ClusterName: "DEFAULT",
	Ephemeral:   true,     // ← 必须 true！
	Weight:      1,
	Enable:      true,
	Healthy:     true,
}
ok, err := namingClient.RegisterInstance(instance)
```

> 🔴 **Nacos 3.x 的坑**：`Ephemeral: false`（持久实例）**注册接口会返回成功，
> 但实例列表里查不到** —— Nacos 3.x 已经不再支持持久实例。
> Go SDK 的 `Ephemeral` 零值是 false，不显式写 `true` 就会踩这个坑（Python/Java 客户端默认就是临时实例）。
>
> 其它 API 差异（v2.3.6 实测）：
> - `ClientConfig` 里**没有** `ServerConfigs` 字段，地址要传给 `vo.NacosClientParam`；
> - `RegisterInstance` / `DeregisterInstance` 都返回 `(bool, error)` 两个值。

---

## 3. Python：零依赖（只用标准库）

本仓库的实现：`scripts/python/nacos_register.py`（注册器）+ `scripts/python/nacos_config.py`（配置读取器）。

**为什么不装 nacos-sdk-python**：三个 Python 服务各有各的运行环境，引入 SDK 意味着三份依赖要对版本；
而我们只需要「注册 + 心跳 + 注销 + 读配置」四个动作，Nacos v1 OpenAPI 就够了。

### 3.1 注册（三个动作）

```python
from nacos_register import NacosRegistrar

reg = NacosRegistrar(
    "cps-cmdb-service",   # serviceName
    9070,                 # port
    server_addr="192.168.32.128:8848",
    namespace="st-observable",
    group="DEFAULT_GROUP", # 注册组
)
reg.start()   # 注册 + 起后台心跳线程（5s 一次）
...
reg.stop()    # 注销（进程退出时调用）
```

底层就是三个 HTTP 调用：

| 动作 | 接口 |
|---|---|
| 注册 | `POST /nacos/v1/ns/instance?serviceName=&groupName=&namespaceId=&ip=&port=&ephemeral=true` |
| 心跳 | `PUT /nacos/v1/ns/instance/beat?...&beat=<json>`（心跳 JSON 放在**查询参数**里，不是 body） |
| 注销 | `DELETE /nacos/v1/ns/instance?serviceName=&groupName=&namespaceId=&ip=&port=&ephemeral=true` |

自测：

```bash
python3 scripts/python/nacos_register.py cli-test 9999
# 注册: True / 心跳: True
```

### 3.2 读配置（配置中心）

```python
from nacos_config import load_config

conf, source = load_config(
    local_path="config/application.yaml",   # 本地兜底
    data_id="application.yaml",
    group="cps-cmdb-service",
    namespace="st-observable",
)
# source == "nacos"（用了配置中心）或 "local"（Nacos 没取到）
```

服务启动日志会打印用的是哪一份（`配置来源：Nacos 配置中心`），
避免出现「改了本地文件却不生效」的白忙。

---

## 4. 三种语言共用的四个坑

1. **心跳不能停**：Nacos 侧 5s 收不到心跳、15s 就把临时实例摘掉。
   进程假死（线程卡住）也会掉实例 —— 排查「服务突然查不到」先看这个。
2. **注册 IP 必须是「别人能访问到的地址」**：
   注册 `127.0.0.1` 等于白注册（网关/别的机器连不上）。
   容器里的服务要注册宿主 IP 或容器 IP。本项目注册的是 `192.168.32.128`。
3. **group 别混**：配置 group 与注册 group 是两回事；注册组统一 DEFAULT_GROUP 才好让网关写一份配置。
4. **Nacos 3.x 的 v1/v2 API 都在废弃**：v2 admin API 已经 410 Gone（提示改用
   `GET /nacos/v3/admin/ns/instance/list`）。本项目用的 v1 接口目前还能用，
   但要开鉴权时得换成带 accessToken 的 v3 调用。

```bash
# 想临时启用兼容 API（v1/v2）在 Nacos 3.x 里：
# nacos.core.api.compatibility.admin.enabled=true
```

---

## 5. 从「注册了」到「网关按服务名转发」

注册只是第一步，APISIX 网关要用 Nacos 做上游发现，还需要：

```yaml
# cps-api-gateway/apisix/apisix.yaml
discovery:
  nacos:
    host:
      - "http://host.docker.internal:8848"   # 容器里不能用 127.0.0.1
    prefix: "/nacos/v1/"
```

```json
// cps-api-gateway/apisix/routes/cmdb.json
"upstream": {
  "discovery_type": "nacos",
  "service_name": "cps-cmdb-service",
  "discovery_args": { "namespace_id": "st-observable", "group_name": "DEFAULT_GROUP" },
  "type": "roundrobin",
  "scheme": "http",
  "pass_host": "rewrite",
  "upstream_host": "host.docker.internal"
}
```

> APISIX 3.11 **自带** nacos discovery（`apisix/discovery/nacos`，走 v1 OpenAPI），
> 不需要自编译带 `nacos-nginx-module` 的 nginx。
> 切过去以后 upstream 不再写 `nodes`，实例列表由 Nacos 决定。
> 详见 `docs/APISIX网关部署.md` 第 9 节。
