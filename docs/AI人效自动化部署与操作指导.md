# AI人效自动化部署与操作指导

更新时间：2026-10-31

## 1. 组件清单

当前涉及组件：

- `cps-feishu-collector-plugin`
- `cps-ai-productivity-service`
- `cps-basic-app-front`
- `Nacos`
- `AstrBot`
- `Elasticsearch`

## 1.1 后续全公司扩展说明

如果后续要把 AI 人效自动化系统推广给全公司使用，当前推荐的扩展方式是：

- 每个组织 / 部门可以独立部署一套 `cps-ai-productivity-service`
- 每个组织 / 部门可以独立部署一套 ES，或者使用共享 ES 中的独立 index 空间
- 全公司统一复用一套 MySQL 用户表

边界说明：

- 共享 MySQL：只存用户主数据、组织关系、飞书身份映射、LDAP / 本地账号映射
- 组织独立 ES：存原始事件、最终统计、事项抽取、AI 日报 / 周报、通知等业务数据
- 组织独立后端：只负责本组织的数据接收、AI 汇总和分析展示
- 平台统一维护空间注册信息，切换空间时调用对应空间后端
- 每个空间自己维护本空间 ES 生命周期和历史数据清理

建议的空间配置字段：

- `spaceId`
- `spaceName`
- `backendBaseUrl`
- `elasticsearchBaseUrl`
- `isBuiltin`
- `status`

当前约定：

- 默认使用内置空间
- 后续新增组织空间时，只需要登记该空间的后端和 ES 信息

### 1.2 采集器的分发模型

采集器按「**一人一台机器**」分发，平台侧只维护公共部分：

| 归平台 | 归使用者 |
| --- | --- |
| 飞书应用凭据（`app_id` / `app_secret`） | 平台账号 `plugin.user-id` |
| 网关地址 `platform.gateway-base-url` | 实例标识 `plugin.instance-id` |
| 权限清单 `feishu.auth-scopes` | 上传凭证 `plugin.upload-token` |
| 重定向 URL `http://127.0.0.1:17891/callback`（**按应用登记一次，所有人共用**） | 飞书授权（自己的机器上做） |

`bin/package.sh` 会打出三个平台的静态二进制包（`linux-amd64` / `darwin-arm64` / `windows-amd64`），
包里带齐脚本、配置模板和文档。使用者解压后：

```bash
bash bin/install.sh <平台账号>     # 生成配置 + 准备目录
bash bin/one-shot.sh               # 授权 → 采集 → 上传
bash bin/start.sh                  # 转守护进程，每天 17:30 自动跑
```

## 2. 部署顺序

推荐顺序：

1. 准备飞书应用权限与安全设置
2. 部署 `cps-feishu-collector-plugin`
3. 完成用户授权
4. 部署 `cps-ai-productivity-service`
5. 部署 `cps-basic-app-front`
6. 配置 AstrBot（见第 5 节，含登录密码与 API Key 创建）
7. 配置 Elasticsearch（见第 6 节）

## 3. 用户侧采集器操作

采集器身份对应关系（本机试点）：

| 项 | 值 |
| --- | --- |
| 平台账号 | `E0028517` |
| 飞书 user_id | `84424136` |
| 姓名 | 李泽然 |
| 飞书 open_id | `ou_8a0f922f843790663a9ba43689782721` |
| union_id | `on_9ec94e836651d718c675336c30ce1559` |
| 邮箱 | lizengxin666@163.com |

`sys_user.feishu_user_id` 已绑定：

```sql
UPDATE aiops_resource.sys_user SET feishu_user_id = '84424136' WHERE account = 'E0028517';
```

### 3.1 初始化

```bash
cd cps-feishu-collector-plugin
bash bin/install.sh E0028517
```

`install.sh` 会问三项（平台账号 / 实例标识 / 上传凭证），然后用 `config/application.release.yaml`
模板生成 `config/application.yaml`。这个模板已经预填了平台侧的公共参数（飞书应用凭据、网关地址、
权限清单），使用者只需要填自己那三项。

> **平台账号不是飞书 user_id**。`plugin.user-id` 填平台账号（如 `E0028517`），它决定本地数据目录名
> 和上报给服务端的 `userId`；飞书身份（`84424136` / `ou_...`）由采集器在授权时自动带上，
> 平台侧通过 MySQL `aiops_resource.sys_user.feishu_user_id` 做绑定。

多用户分发时，把 `releases/` 下的压缩包给对方，对方解压后跑 `bin/install.sh` 即可：

```bash
tar -xzf cpo-feishu-collector-plugin-linux-amd64.tar.gz
cd cpo-feishu-collector-plugin-linux-amd64
bash bin/install.sh E0028518
```

压缩包内含静态编译的 Go 二进制（`bin/cpo-feishu-collector-plugin`），目标机器**不需要装 Go、
不需要 Python、不需要任何运行时依赖**。

### 3.2 飞书应用配置

采集器用自己的飞书应用做用户 OAuth 授权，应用信息：

| 项 | 值 |
| --- | --- |
| app_id | `cli_a93b3c17c038dbc0` |
| app_secret | `moHBsrXw49Ve6c9C9L21HgozaN3G6eyw` |
| 应用名称 | 运维小卧龙 |

`config/application.yaml` 关键项：

```yaml
plugin:
  instance-id: ${PLUGIN_INSTANCE_ID:feishu-collector-li-zeran}
  tenant-id: ${PLUGIN_TENANT_ID:st-observable}
  user-id: ${PLUGIN_USER_ID:E0028517}
  upload-token: ${PLUGIN_UPLOAD_TOKEN:replace-me}

platform:
  # 走 KrakenD 网关，网关再路由到 cps-ai-productivity-service
  gateway-base-url: ${PLATFORM_GATEWAY_BASE_URL:http://127.0.0.1:9000}

feishu:
  app-id: ${FEISHU_APP_ID:cli_a93b3c17c038dbc0}
  app-secret: ${FEISHU_APP_SECRET:moHBsrXw49Ve6c9C9L21HgozaN3G6eyw}
  redirect-uri: ${FEISHU_REDIRECT_URI:http://127.0.0.1:17891/callback}
  # 监听所有网卡，换机器授权时回调才打得到
  callback-addr: ${FEISHU_CALLBACK_ADDR:0.0.0.0:17891}
  # 留 replace-me 时自动按 plugin.user-id 推导成 data/<平台账号>/meta/feishu-user-token.json
  user-token-file: ${FEISHU_USER_TOKEN_FILE:replace-me}
```

飞书开发者后台（应用 `cli_a93b3c17c038dbc0`）必须一次性配齐：

1. `开发配置 -> 安全设置 -> 重定向 URL`：加 `http://127.0.0.1:17891/callback`
2. 权限管理开通：`offline_access`、`im:chat:readonly`、`im:message:readonly`、`im:message.p2p_msg:get_as_user`、`im:message.group_msg:get_as_user`
3. 发布应用版本

> 第 1 步没做的话，授权页会直接报 `redirect_uri 请求不合法`，采集器拿不到 user token。
>
> 关于「刷新 `user_access_token`」开关：新版后台已经没有这个独立开关，刷新能力来自 `offline_access` 权限本身——只要它在第 2 步的权限列表里并发布了版本，授权返回的 JSON 就会带 `refresh_token`，采集器据此自动续期。授权完检查一下 `data/E0028517/meta/feishu-user-token.json` 里有没有 `refresh_token` 字段，没有就说明 `offline_access` 没开通。

### 3.3 首次授权

采集器是 **Go 写的静态二进制**（`dist/current/cpo-feishu-collector-plugin`，9.4M，`statically linked`），运行时不依赖 Go / Node / Python。仓库里的 `bin/collector.mjs` + `package.json` 是试点期的假数据生成器，跟真采集无关。

**推荐一条命令搞定（授权 → 采集 → 上传）：**

```bash
bash bin/one-shot.sh
```

脚本会自动判断 token 是否存在 / 过期，缺授权就打印链接，授权完接着采集上传。

单独授权：

```bash
bash bin/authorize.sh E0028517
```

命令会打印授权链接并在 `17891` 起本地回调服务，**10 分钟后自动退出**，超时了就重跑一次。

> 注意 `plugin.user-id` 填的是**平台账号 `E0028517`**，不是飞书 user_id `84424136`。采集器拿这个值同时当本地数据目录名和上报给服务端的 `userId`，前端和服务端默认查的都是 `E0028517`；飞书身份通过 MySQL `sys_user.feishu_user_id` 绑定。

#### 授权要在哪台机器做

取决于 `redirect-uri` 写的是谁——回调是**浏览器**去访问那个 URL：

| `redirect-uri` | 后台需登记 | 授权可以在哪做 |
| --- | --- | --- |
| `http://127.0.0.1:17891/callback` | 是 | 只能在采集器这台机器上做 |
| `http://192.168.32.128:17891/callback` | 是 | **任意机器**，浏览器直接回调到采集器 |
| 隧道域名（frp / ngrok） | 是 | 任意机器，且不挑 IP |

想脱离本机，把配置改成采集器的局域网 IP：

```yaml
feishu:
  redirect-uri: ${FEISHU_REDIRECT_URI:http://192.168.32.128:17891/callback}
  callback-addr: ${FEISHU_CALLBACK_ADDR:0.0.0.0:17891}
```

同时在开发者后台「安全设置 → 重定向 URL」里加同一条地址。**顺序上先加后台再改配置**，否则授权页会报 `redirect_uri 请求不合法`。改完以后授权不用再抄 code，一次登记长期复用。

> 重定向 URL 是**按应用登记**的，跟采集次数无关。登记一次 `127.0.0.1:17891/callback`，以后每次授权都复用；只有换端口或改 IP 才需要再加。
>
> 多人分发场景下，`127.0.0.1` 指的就是**每个使用者自己那台机器**（他在自己机器上跑采集器、
> 在自己机器上点授权），所以后台登记这一条就够所有人用，不需要给每个人单独登记重定向 URL。
> 采集器每次启动、每个人第一次授权，都不用再加白名单。

只想看链接不立刻回调：

```bash
./dist/current/cpo-feishu-collector-plugin --print-auth-url
```

**兜底：手动取 code。** 浏览器跳转到回调地址打不开也没关系（`127.0.0.1` 指的是浏览器所在机器，在别的机器授权时必然打不开），地址栏里仍然带着 `?code=xxx&state=yyy`，把 `code` 抄出来直接换 token：

```bash
bash bin/one-shot.sh --auth-code '<code>'
```

> 换取 token 时用的 `redirect_uri` 必须和授权时一致，所以走这条路要保持配置里的 `redirect-uri` 不变。
>
> 排查时不要拿 `curl` 去打 `/callback` 试连通性：回调处理器把 `state` 不匹配当成致命错误，会直接终止整个授权流程（日志里是 `oauth state mismatch`），得重跑一次 `--authorize`。想确认端口通不通，看 `ss -lnt | grep 17891` 就够了。

#### 授权页卡在登录循环

飞书账号如果绑的是**豆包 IDP**，浏览器里没有豆包登录态时会在两个页面之间无限弹：

```
accounts.feishu.cn/accounts/page/login
  → doubao.com/flow-account/oauth/authorize/unlogin
  → www.feishu.cn/suite/passport/authentication/idpx/doubao/callback?error=login_required
  → accounts.feishu.cn/accounts/page/login   （又回来了）
```

这时候**根本到不了「同意授权」那一步**，采集器自然收不到回调。解法：先在同一个浏览器登录 `www.doubao.com`，或者在飞书登录页换手机号 / 扫码方式登录。

授权成功后 token 落在 `data/E0028517/meta/feishu-user-token.json`，含 `refresh_token`，过期会自动刷新。

### 3.4 单次采集

```bash
bash bin/collect-once.sh --user E0028517
```

`collect-once.sh` 默认**只落本地不上报**（脚本层默认 `--no-upload`），要推给服务端加 `--upload`：

```bash
bash bin/collect-once.sh --user E0028517 --upload
```

> 注意区分两层：`collect-once.sh` 的 `--upload` / `--no-upload` 是**脚本**的参数；
> Go 二进制自身只有 `--once` 和 `--no-upload`，**没有** `--upload` 这个 flag（上传是二进制的默认行为）。
> 直接调二进制想只落本地就写 `--once --no-upload`。

### 3.5 守护运行

```bash
bash bin/start.sh
bash bin/stop.sh
bash bin/status.sh
```

说明：

- 当前默认不要求用户自己写 `crontab`
- 插件内置守护模式默认每天 `17:30` 执行一次
- 统计窗口由 `collector.lookback-days` 控制，**默认 `7` 天**（不是 1 天）。飞书消息量少的账号
  1 天窗口常常采不到东西，回看 7 天才能覆盖到真实消息。用 `PLUGIN_LOOKBACK_DAYS` 可以覆盖：

  ```yaml
  collector:
    lookback-days: ${PLUGIN_LOOKBACK_DAYS:7}
  ```

- PID / 日志按平台账号分文件，多人同机互不覆盖：
  `logs/collector-<平台账号>.pid`、`logs/collector-<平台账号>.out`
- `bin/collector.mjs` 是生成假数据的试点脚本，真正采集走 `dist/current/cpo-feishu-collector-plugin`（Go 版）

### 3.6 一台机器采集多个人

可以。每个平台账号一套独立的 token、数据目录、PID 和日志，互不干扰：

```bash
# 1. 各人各自授权（token 落在各自目录）
PLUGIN_USER_ID=E0028517 bash bin/authorize.sh E0028517
PLUGIN_USER_ID=E0028518 bash bin/authorize.sh E0028518

# 2. 各起一个守护进程
PLUGIN_USER_ID=E0028517 bash bin/start.sh
PLUGIN_USER_ID=E0028518 bash bin/start.sh

# 3. 查看 / 停止（同样带 PLUGIN_USER_ID 区分）
PLUGIN_USER_ID=E0028517 bash bin/status.sh
PLUGIN_USER_ID=E0028518 bash bin/status.sh
PLUGIN_USER_ID=E0028517 bash bin/stop.sh
PLUGIN_USER_ID=E0028518 bash bin/stop.sh
```

**但更推荐的是"一人一台机器"**：授权回调 `http://127.0.0.1:17891/callback` 打的是浏览器所在的
机器，多人在同一台机器上轮流授权要抢同一个 17891 端口，token 容易串。多人分发时让每个人在
**自己的机器**上跑，平台侧只需要登记一次 `127.0.0.1` 这个重定向 URL，所有人共用。

同机多人还有一个副作用：两个采集进程共用一个飞书应用（`cli_a93b3c17c038dbc0`），飞书侧对
`user_access_token` 的并发签发有频控，短时间内连续授权可能出现 `code 已被使用` / 频控报错，
隔开几十秒重试即可。

## 4. 服务端部署

### 4.1 AI 人效服务

```bash
cd cps-ai-productivity-service
cp config/application.example.yaml config/application.yaml
python3 -m pip install -r requirements.txt
python3 app.py
```

### 4.2 上传凭证（采集器 → 服务端）

采集器上报数据时带 `x-upload-token` 请求头，服务端校验后才收：

```yaml
# cps-ai-productivity-service/config/application.yaml
collector:
  # 不配就不校验（单机试点可跑通），配上之后凭证不对直接 401
  upload-token: ${COLLECTOR_UPLOAD_TOKEN:请换成随机长字符串}
```

```yaml
# cps-feishu-collector-plugin/config/application.yaml
plugin:
  upload-token: ${PLUGIN_UPLOAD_TOKEN:请换成同一个字符串}
```

> **走网关时必须让网关放行这个 header。** 网关已从 KrakenD 切换为 **APISIX**，
> APISIX 默认透传全部请求头，不需要额外配置（KrakenD 需要在 `input_headers` 白名单里逐个列出，
> 漏一个就会被静默丢掉 —— 表现是网关返回 401 但直连 9060 是通的）。

验证：

```bash
# 直连服务：不带 / 带错 / 带对
curl -s -o /dev/null -w "%{http_code}\n" -X POST \
  http://127.0.0.1:9060/api/productivity/plugin/upload/chat-events -d '{}'
curl -s -o /dev/null -w "%{http_code}\n" -X POST \
  -H "x-upload-token: wrong" http://127.0.0.1:9060/api/productivity/plugin/upload/chat-events -d '{}'
curl -s -o /dev/null -w "%{http_code}\n" -X POST \
  -H "x-upload-token: $COLLECTOR_UPLOAD_TOKEN" http://127.0.0.1:9060/api/productivity/plugin/upload/chat-events -d '{}'
# 期望：401 / 401 / 200
```

### 4.3 前端

```bash
cd cps-basic-app-front
PATH=/home/kali/.local/bin:/home/kali/.hermes/node/bin:$PATH npm run build
```

## 5. AstrBot 配置

`cps-ai-productivity-service` 通过 AstrBot 的 Open API 生成日报，鉴权用 `X-API-Key` 请求头。

### 5.1 启动容器

```bash
cd AstrBot
sudo docker compose up -d
sudo docker ps | grep astrbot
```

端口：`6185`（WebUI / Open API）、`6199`（OneBot v11 NapCat，可选）。

### 5.2 登录密码

AstrBot 首次启动会把随机强密码打到容器日志里，旧版的 `astrbot` 默认密码已废弃：

```bash
sudo docker logs astrbot 2>&1 | grep -A 2 "Initial username"
```

输出示例：

```text
Initial username: astrbot
Initial password: A6UmUTxFrJ61WIPL0sLCguZ1
```

该初始密码只在首次启动时打印一次，本机环境已在 WebUI 改过，当前登录账号为：

| 项 | 值 |
| --- | --- |
| 地址 | `http://127.0.0.1:6185` |
| 用户名 | `astrbot` |
| 密码 | `Cxmt@202511` |

> 密码是在 WebUI（`http://127.0.0.1:6185` → 登录）里改的，容器日志里的初始密码已失效。本文档记录的是本机预发布环境凭据，生产环境请自行更换，且不要把真实密码 / API Key 提交到公共仓库。

### 5.3 登录获取 JWT

```bash
curl -s -X POST http://127.0.0.1:6185/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"astrbot","password":"Cxmt@202511"}'
```

返回体 `data.token` 是 dashboard 的 JWT，后续调用管理接口要用它：

```text
{"status":"ok","data":{"token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...","username":"astrbot"}}
```

### 5.4 创建 API Key

给后端单独建一个 API Key，不要复用 dashboard 账号密码。

```bash
TOKEN="<5.3 拿到的 token>"

curl -s -X POST http://127.0.0.1:6185/api/v1/api-keys \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"cps-ai-productivity-service","scopes":["bot","provider","config","chat","persona"]}'
```

返回体 `data.api_key` 是明文 Key，**只在创建时返回一次，务必立即保存**：

```text
{"status":"ok","data":{"key_id":"a9e85a55-...","key_prefix":"abk_bnrYGcgp","api_key":"abk_bnrYGcgpiUj3ORHi43APPgNnO18h_UkNZQpNILD_8is", ...}}
```

本机当前环境已创建的 Key：

| 项 | 值 |
| --- | --- |
| 名称 | `cps-ai-productivity-service` |
| 权限范围 | `bot`、`provider`、`config`、`chat`、`persona` |
| API Key | `abk_bnrYGcgpiUj3ORHi43APPgNnO18h_UkNZQpNILD_8is` |
| 有效期 | 不过期 |

注意：

- 路由是 `/api/v1/api-keys`（带 `/v1`），不是 `/api/api-keys`
- `scopes` 不含 `chat:admin` 时，请求体里的 `username` 只能是调用方身份，不能是 AstrBot 管理员账号，否则报 `username is reserved for an AstrBot administrator`
- 忘记 Key 只能撤销重建，已保存的 Key 无法二次查看

### 5.5 写入服务端配置

`cps-ai-productivity-service/config/application.yaml`：

```yaml
astrbot:
  base-url: ${ASTRBOT_BASE_URL:http://127.0.0.1:6185}
  api-key: ${ASTRBOT_API_KEY:abk_bnrYGcgpiUj3ORHi43APPgNnO18h_UkNZQpNILD_8is}
  username: ${ASTRBOT_USERNAME:productivity-bot}
  config-id: ${ASTRBOT_CONFIG_ID:default}
  selected-provider: ${ASTRBOT_SELECTED_PROVIDER:anthropic/MiniMax-M3}
  selected-model: ${ASTRBOT_SELECTED_MODEL:MiniMax-M3}
```

服务端实际调用的是 `POST {base-url}/api/v1/chat`，请求头带 `X-API-Key`。

### 5.6 配置模型提供商

后端只认 `selected-provider` / `selected-model` 对应的提供商 id，模型没配好时日报会返回「未找到指定的提供商」。

查看已配置的提供商：

```bash
KEY="<5.4 拿到的 API Key>"
curl -s http://127.0.0.1:6185/api/v1/providers -H "X-API-Key: $KEY"
```

添加 OpenAI 兼容的 DeepSeek 提供商：

```bash
curl -s -X POST http://127.0.0.1:6185/api/v1/providers \
  -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{
    "id": "deepseek",
    "type": "openai_chat_completion",
    "enable": true,
    "provider_type": "chat_completion",
    "provider": "deepseek",
    "key": ["<DeepSeek API Key>"],
    "api_base": "https://api.deepseek.com",
    "model": "deepseek-v4-flash",
    "timeout": 120
  }'
```

坑位提示：

- `type` 必须写注册名 `openai_chat_completion`，写成 `openai` 会报 `Provider adapter not found: openai(deepseek). Skipped.`；Anthropic 兼容的注册名是 `anthropic_chat_completion`
- 提供商配置落在 `AstrBot/data/cmd_config.json` 的 `provider` 数组里（不是 `providers`），`provider_sources` 是另一种“来源复用”配置，本场景用不到
- `key` 是数组，可以放多个 key 轮询，也可以写 `$ENV_VAR` 走环境变量
- 换 key 用 `PUT /api/v1/providers/by-id`，请求体 `{"provider_id":"deepseek","config":{...}}`，改完实时生效不用重启
- 提供商 id 可以带 `/`，AstrBot 会把 `anthropic/MiniMax-M3` 这种「适配器/模型」形式直接当 id 用，`selected-provider` 要和它完全一致

本机当前环境实际生效的提供商：

| id | type | model | api_base |
| --- | --- | --- | --- |
| `anthropic/MiniMax-M3` | `anthropic_chat_completion` | `MiniMax-M3` | `https://api.minimaxi.com/anthropic` |
| `deepseek` | `openai_chat_completion` | `deepseek-v4-flash` | `https://api.deepseek.com` |

`anthropic/MiniMax-M3` 的 key 已配好，服务端 `selected-provider` / `selected-model` 已切过去，日报能正常由模型生成。`deepseek` 那条的 `key` 还是占位值 `REPLACE_WITH_YOUR_DEEPSEEK_API_KEY`，要用得先填真实 DeepSeek Key。

### 5.7 验证

```bash
curl -s http://127.0.0.1:9060/api/productivity/astrbot/status
```

`configured`、`apiKeyConfigured`、`summaryGenerationReady` 都为 `true` 说明配置到位；再调一次日报生成确认返回的是模型内容而不是错误提示：

```bash
curl -s -X POST http://127.0.0.1:9060/api/productivity/report/daily/summary/generate \
  -H 'Content-Type: application/json' -d '{"userId":"E0028517"}'
```

## 6. Elasticsearch 配置建议

当前配置项位于：

- `cps-ai-productivity-service/config/application.yaml`

建议至少配置：

- `elasticsearch.enabled=true`
- `elasticsearch.base-url=http://<es-host>:9200`
- `elasticsearch.username` / `elasticsearch.password`（或 `elasticsearch.api-key`）
- `elasticsearch.raw-index-prefix=cpo-productivity-chat-raw`
- `elasticsearch.summary-index-prefix=cpo-productivity-summary`

### 6.1 本机 ES 启停与账号

ES 以二进制方式部署在 `/data/middleware/elasticsearch`，systemd 单元 `elasticsearch-star-devops`：

```bash
sudo systemctl enable --now elasticsearch-star-devops
sudo systemctl status elasticsearch-star-devops
sudo tail -f /data/middleware/elasticsearch/logs/star-devops-es.log
```

| 项 | 值 |
| --- | --- |
| 地址 | `http://127.0.0.1:9200` |
| 版本 | `8.13.4` |
| 账号 | `elastic` |
| 密码 | `YZLtHFV=JHVd=b9-7mJJ` |

重置密码：

```bash
cd /data/middleware/elasticsearch/current
sudo -u elastic ES_PATH_CONF=/data/middleware/elasticsearch/conf \
  ./bin/elasticsearch-reset-password -u elastic -b
```

前置条件：`vm.max_map_count` 必须 ≥ 262144（`/etc/sysctl.d/99-elasticsearch.conf`）。

### 6.2 保留策略（ILM）

服务端写入的索引按前缀带日期（`{prefix}-YYYY.MM.DD`），索引模板已绑定 ILM 策略：

| 索引前缀 | ILM 策略 | 删除时间 |
| --- | --- | --- |
| `cpo-productivity-chat-raw-*` | `cpo-productivity-raw-retention` | 15 天 |
| `cpo-productivity-summary-*` | `cpo-productivity-summary-retention` | 180 天 |

模板与策略是幂等的，重复下发即可覆盖更新：

```bash
curl -u "elastic:$PWD" -X PUT "http://127.0.0.1:9200/_index_template/cpo-productivity-chat-raw-template" \
  -H 'Content-Type: application/json' -d '{"index_patterns":["cpo-productivity-chat-raw-*"],"priority":100,"template":{"settings":{"number_of_shards":1,"number_of_replicas":0,"index.lifecycle.name":"cpo-productivity-raw-retention"}}}'
```

### 6.3 验证

```bash
curl -u "elastic:$PWD" "http://127.0.0.1:9200/_cat/indices/cpo-productivity-*?v"
```

### 6.4 幂等：重复采集不会灌重复数据

采集器默认回看 7 天、每天跑一次，也就是说**同一条飞书消息会被反复采集到**。服务端写入 ES 时
用确定性 `_id`，重复采集就是覆盖同一篇文档，ES 里的条数才等于真实消息数：

| 索引 | `_id` 取值 |
| --- | --- |
| `cpo-productivity-chat-raw-*` | 飞书 `message_id`；取不到时按 `chatId + occurredAt + senderOpenId + 内容前 200 字` 算 SHA1 |
| `cpo-productivity-summary-*` | 租户 + 平台账号 + 报告日期 算 SHA1（前缀 `daily-`） |

采集器侧要把 `messageId` 一路带上来：`cmd/collector/main.go` 的 `realChatMessage.MessageID` ←
`im/v1/messages` 返回的 `message_id`，服务端 `build_chat_event_documents` 落成 `messageId` 字段。

验证幂等（连采两次，条数应该不变）：

```bash
BEFORE=$(curl -s -u "elastic:$PWD" "http://127.0.0.1:9200/cpo-productivity-chat-raw-*/_count" | python3 -c 'import json,sys;print(json.load(sys.stdin)["count"])')
cd cps-feishu-collector-plugin && ./dist/current/cpo-feishu-collector-plugin --once
AFTER=$(curl -s -u "elastic:$PWD" "http://127.0.0.1:9200/cpo-productivity-chat-raw-*/_count" | python3 -c 'import json,sys;print(json.load(sys.stdin)["count"])')
echo "采集前 $BEFORE / 采集后 $AFTER"   # 两者应当相等
```

> 早期版本没做幂等：`_id` 交给 ES 自动生成，回看 7 天意味着每条消息在 ES 里存了 7 份，
> 日报更是每次采集多一篇同一天的。现在两处都改成确定性 `_id`。
>
> 没有平台账号（`userId` 为空）的上报**不写 ES**——数据无从归属，写进去只会是没人认领的垃圾。
> 服务端会返回 `{"indexed": 0, "skipped": "missing userId"}` 并跳过。

## 7. 默认保留策略

- 原始事件：15 天
- 聚合统计：180 天

## 8. 验证步骤

### 8.1 验证采集器

检查：

- `data/<userId>/latest-report.json`
- `data/<userId>/raw-chat/*.json`

### 8.2 验证 AI 人效服务

检查：

- `GET /healthz`
- `GET /api/productivity/report/daily/latest`
- `GET /api/productivity/plugin/upload/chat-events/latest`
- `GET /api/productivity/astrbot/status`

### 8.3 验证日报生成

检查：

- `POST /api/productivity/report/daily/summary/generate`
- `GET /api/productivity/report/daily/summary/latest`

### 8.4 验证 ES 落库

服务端只写不读，ES 里没有数据说明写入链路没通：

```bash
curl -u "elastic:$PWD" "http://127.0.0.1:9200/_cat/indices/cpo-productivity-*?v"
```

按 `pluginInstanceId` 看某个采集器写进去了多少：

```bash
curl -s -u "elastic:$PWD" "http://127.0.0.1:9200/cpo-productivity-chat-raw-*/_search?size=0" \
  -H 'Content-Type: application/json' \
  -d '{"query":{"term":{"pluginInstanceId.keyword":"feishu-collector-li-zeran"}}}' \
  | python3 -c 'import json,sys;print(json.load(sys.stdin)["hits"]["total"]["value"])'
```

### 8.5 验证幂等

连续采集两次，条数不应变化（详见 6.4）：

```bash
for i in 1 2; do
  (cd cps-feishu-collector-plugin && ./dist/current/cpo-feishu-collector-plugin --once)
  curl -s -u "elastic:$PWD" "http://127.0.0.1:9200/cpo-productivity-chat-raw-*/_count" \
    | python3 -c 'import json,sys;print("原始事件:",json.load(sys.stdin)["count"])'
  curl -s -u "elastic:$PWD" "http://127.0.0.1:9200/cpo-productivity-summary-*/_count" \
    | python3 -c 'import json,sys;print("日报:",json.load(sys.stdin)["count"])'
done
```

## 9. 运维建议

- 用户侧默认只保留采集器运行权限
- 密钥不写入前端
- 上传 token 由服务端控制
- ES 只开放给服务端
- AstrBot 的 API Key 独立于 dashboard 账号，可单独撤销
- AstrBot 初始密码登录后立即修改，不要长期使用日志里的初始密码
- 用户表维护飞书 `open_id` 关联
- 全公司推广时，不建议把所有组织的人效统计全部塞进一个后端进程里
- 推荐按组织独立部署后端 + ES，共享 MySQL 用户表
- 用户本地清理脚本不会删除服务端 ES 数据
- 服务端清理任务必须携带 `spaceId`，禁止跨空间删除
- 采集器分发包只带静态二进制，目标机器不需要装 Go / Python / Node
- 重定向 URL 是**按应用**登记的，不是按人登记：`127.0.0.1:17891/callback` 登记一次，
  所有人各自在自己机器上授权都能用；只有**换回调地址或端口**才需要重新登记
- 上传凭证按环境隔离，预发布和生产用不同值；生产环境务必配置 `collector.upload-token`，
  并同步把 `X-Upload-Token` 加进 KrakenD 的 `input_headers`
