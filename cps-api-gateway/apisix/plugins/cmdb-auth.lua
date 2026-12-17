-- =====================================================================
-- APISIX 自定义插件：统一认证（本地验签 + Redis 注销态检查）
--
-- 作用：把「这个请求是谁发的、token 还有效吗」在网关层一次性解决，
--      下游微服务不再重复解析 JWT，只读网关注入的身份头。
--
-- 处理流程：
--   1. 取 token：兼容本项目在用的 `Token` 头，也兼容标准的 `Authorization: Bearer`
--   2. 本地验签（resty.jwt，HS512）—— 纯内存计算，~0.1ms，不转发 auth-all
--   3. 查 Redis 黑名单（auth-all 注销时写 logoutToken_<token>）—— 注销即失效
--   4. 删掉客户端可能伪造的身份头，再写入网关解析出来的身份头
--
-- 密钥：从环境变量 AUTH_JWT_SECRET 读（与 auth-all 同一把）。
--        没配就直接 500，避免出现「网关验签用随机密钥」的假象。
--
-- 依赖：APISIX 3.11 镜像自带 lua-resty-jwt（resty.jwt）与 openresty 的 resty.redis，
--        不需要额外装 luarocks 包。
-- =====================================================================
local core = require("apisix.core")
local jwt = require("resty.jwt")
local redis = require("resty.redis")

local _M = {
    version = 0.1,
    priority = 1000,
    schema = {
        type = "object",
        properties = {
            -- 留空则从环境变量 AUTH_JWT_SECRET 取
            secret = { type = "string", minLength = 64 },
            -- Redis 黑名单检查（可选）：不配就只验签
            redis_host = { type = "string" },
            redis_port = { type = "integer", default = 6379 },
            redis_password = { type = "string" },
            redis_db = { type = "integer", default = 0 },
            -- 黑名单 key 前缀，要和 auth-all 的 CommonConstant.CachePrefix.LOGOUT_TOKEN 一致
            redis_prefix = { type = "string", default = "logoutToken_" },
            -- 放行的路径清单：以 | 分隔，精确匹配；项以 * 结尾表示前缀匹配。
            -- 例："/auth/login|/auth/loginMode|/auth/captcha|/auth/refreshToken"
            -- 注意：这不是正则（Lua 模式串不支持 | 分支）
            skip_paths = { type = "string" },
            -- 注入哪些身份头
            inject_headers = {
                type = "array",
                items = { type = "string" },
                default = { "X-User-Id", "X-Account" },
            },
        },
    },
}

local function log_err(msg)
    core.log.warn("[cmdb-auth] ", msg)
end

-- 取请求路径（不含 query）
-- 注意：APISIX 3.11 的 core.request 没有 get_path，而 nginx/APISIX 也没有
-- `$path` 这个变量（ctx.var.path 恒为 nil），要用的是 `$uri`。
-- 取不到时退回 $request_uri 并去掉 ? 后面的 query。
local function get_path(ctx)
    local path = ctx.var.uri
    if not path or path == "" then
        local raw = ctx.var.request_uri
        if raw then
            path = string.match(raw, "^[^?]*")
        end
    end
    return path or ""
end

-- 判断路径是否在白名单里。
-- skip_paths 是一份「| 分隔的路径清单」，不是正则：
--   - 精确匹配：/auth/login
--   - 前缀匹配：/auth/public/*
-- 注意 Lua 的模式串（string.find 的第 4 个参数）**不支持 | 分支**，
-- 写成 "^/auth/(login|captcha)$" 是永远匹配不上的，必须按下面这种清单写法。
local function path_allowed(path, skip_paths)
    for item in string.gmatch(skip_paths, "[^|]+") do
        item = item:gsub("^%s+", ""):gsub("%s+$", "")
        if item ~= "" then
            if string.sub(item, -1) == "*" then
                local prefix = string.sub(item, 1, -2)
                if string.sub(path, 1, #prefix) == prefix then
                    return true
                end
            elseif path == item then
                return true
            end
        end
    end
    return false
end

-- 从请求头取 token：优先本项目的 Token 头，其次标准的 Authorization: Bearer
local function extract_token(ctx)
    local token = core.request.header(ctx, "Token")
    if token and token ~= "" then
        return token
    end
    local auth = core.request.header(ctx, "Authorization")
    if auth and auth:find("Bearer ") then
        return auth:sub(8)
    end
    return nil
end

-- 查 Redis 黑名单：命中即视为已注销
local function is_revoked(conf, token)
    if not conf.redis_host then
        return false
    end
    local red = redis:new()
    red:set_timeouts(200, 200, 200)
    local ok, err = red:connect(conf.redis_host, conf.redis_port or 6379)
    if not ok then
        -- Redis 不可用时**放行**（fail-open）：认证网关不能因为缓存故障把所有用户挡在门外
        log_err("redis connect failed: " .. tostring(err))
        return false
    end
    if conf.redis_password then
        red:auth(conf.redis_password)
    end
    if conf.redis_db and conf.redis_db ~= 0 then
        red:select(conf.redis_db)
    end
    local value = red:get((conf.redis_prefix or "logoutToken_") .. token)
    red:set_keepalive(10000, 100)
    -- 注意：key 不存在时 lua-resty-redis 返回的是 ngx.null（lightuserdata），
    -- 既不是 nil 也不是 false，必须单独判掉，否则所有 token 都会被当成「已注销」。
    if value == nil or value == false or value == ngx.null then
        return false
    end
    return true
end

function _M.rewrite(conf, ctx)
    -- 白名单路径直接放行（登录、验证码、刷新 token 等）
    if conf.skip_paths and conf.skip_paths ~= "" then
        if path_allowed(get_path(ctx), conf.skip_paths) then
            return
        end
    end

    local token = extract_token(ctx)
    if not token or token == "" then
        return 401, { code = 401, message = "Missing token" }
    end

    local secret = conf.secret
    if not secret or secret == "" then
        secret = os.getenv("AUTH_JWT_SECRET")
    end
    if not secret or secret == "" then
        log_err("没有配置 AUTH_JWT_SECRET，无法验签")
        return 500, { code = 500, message = "Auth secret not configured" }
    end

    -- 本地验签（HS512），不请求 auth-all
    local jwt_obj = jwt:verify(secret, token)
    if not jwt_obj or not jwt_obj.verified then
        return 401, { code = 401, message = "Invalid or expired token" }
    end

    -- 注销态：auth-all 注销时把 token 写进 Redis 黑名单
    if is_revoked(conf, token) then
        return 401, { code = 401, message = "Token revoked" }
    end

    local payload = jwt_obj.payload or {}

    -- 先删掉客户端可能伪造的身份头，再写网关解析出来的。
    -- 注意：core.request.set_header 传 nil 会报错，删除请求头要用 ngx.req.clear_header。
    local headers = conf.inject_headers or { "X-User-Id", "X-Account" }
    for _, h in ipairs(headers) do
        ngx.req.clear_header(h)
    end
    core.request.set_header(ctx, "X-User-Id", tostring(payload.userId or payload.sub or ""))
    core.request.set_header(ctx, "X-Account", tostring(payload.account or ""))
end

return _M
