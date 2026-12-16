package com.iflytek.itsc.auth.service.util;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.SignatureAlgorithm;
import io.jsonwebtoken.security.Keys;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.security.Key;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;

/**
 * JWT工具类，使用JJWT库实现真实的JWT验证功能
 */
public class JWTUtil {
    
    private static final Logger logger = LoggerFactory.getLogger(JWTUtil.class);
    
    /**
     * JWT 签名密钥。
     *
     * 以前这里是 Keys.secretKeyFor(HS512) —— **每次进程启动随机生成一把**，
     * 结果就是：服务一重启，浏览器里所有已登录的 token 全部失效，
     * 首页接口报「JWT signature does not match」，用户被硬踢下线。
     *
     * 现在按下面的顺序取密钥，保证**重启后老 token 仍然有效**：
     *   1) 系统属性 token.jwt-secret
     *   2) 环境变量 TOKEN_JWT_SECRET
     *   3) 落盘文件 ~/.auth-all/jwt.secret（首次随机生成，之后一直复用）
     */
    private static final Key SECRET_KEY = resolveSecretKey();

    private static Key resolveSecretKey() {
        String configured = System.getProperty("token.jwt-secret");
        if (configured == null || configured.trim().isEmpty()) {
            configured = System.getenv("TOKEN_JWT_SECRET");
        }
        if (configured != null && !configured.trim().isEmpty()) {
            // HS512 要求密钥至少 64 字节，这里统一取 SHA-512 摘要，长度固定
            return Keys.hmacShaKeyFor(sha512(configured.trim()));
        }
        return Keys.hmacShaKeyFor(readOrCreatePersistedSecret());
    }

    private static byte[] sha512(String raw) {
        try {
            return java.security.MessageDigest.getInstance("SHA-512").digest(raw.getBytes("UTF-8"));
        } catch (Exception e) {
            throw new IllegalStateException("计算 JWT 密钥摘要失败", e);
        }
    }

    /** 读取落盘的密钥；没有就生成一份并保存。 */
    private static byte[] readOrCreatePersistedSecret() {
        try {
            java.io.File dir = new java.io.File(System.getProperty("user.home", "."), ".auth-all");
            java.io.File file = new java.io.File(dir, "jwt.secret");
            if (file.exists()) {
                byte[] raw = java.nio.file.Files.readAllBytes(file.toPath());
                if (raw.length >= 64) {
                    return raw;
                }
            }
            if (!dir.exists() && !dir.mkdirs()) {
                logger.warn("无法创建密钥目录：{}，本次使用临时密钥（重启后 token 会失效）", dir);
                return Keys.secretKeyFor(SignatureAlgorithm.HS512).getEncoded();
            }
            byte[] raw = Keys.secretKeyFor(SignatureAlgorithm.HS512).getEncoded();
            java.nio.file.Files.write(file.toPath(), raw);
            logger.info("已生成 JWT 签名密钥：{}", file.getAbsolutePath());
            return raw;
        } catch (Exception e) {
            logger.warn("读取/生成落盘 JWT 密钥失败（{}），本次使用临时密钥", e.getMessage());
            return Keys.secretKeyFor(SignatureAlgorithm.HS512).getEncoded();
        }
    }
    
    // 令牌前缀，实际项目中可以从配置文件读取
    private static final String TOKEN_PREFIX = "Bearer ";
    
    /**
     * 从token中获取用户账号
     */
    public static String getAccount(String token) {
        try {
            // 检查token是否为null或空字符串
            if (token == null || token.trim().isEmpty()) {
                logger.warn("Token is null or empty when getting account");
                return null;
            }
            
            // 移除可能的令牌前缀
            if (token.startsWith(TOKEN_PREFIX)) {
                token = token.substring(TOKEN_PREFIX.length());
            }
            
            Claims claims = parseToken(token);
            return claims != null ? claims.get("account", String.class) : null;
        } catch (Exception e) {
            logger.error("Failed to get account from token: {}", e.getMessage());
            return null;
        }
    }

    /**
     * 从token中获取用户ID
     */
    public static String getUserId(String token) {
        try {
            // 检查token是否为null或空字符串
            if (token == null || token.trim().isEmpty()) {
                logger.warn("Token is null or empty when getting userId");
                return null;
            }
            
            // 移除可能的令牌前缀
            if (token.startsWith(TOKEN_PREFIX)) {
                token = token.substring(TOKEN_PREFIX.length());
            }
            
            Claims claims = parseToken(token);
            return claims != null ? claims.get("userId", String.class) : null;
        } catch (Exception e) {
            logger.error("Failed to get userId from token: {}", e.getMessage());
            return null;
        }
    }

    /**
     * 从token中获取签发时间
     */
    public static long getIat(String token) {
        try {
            // 检查token是否为null或空字符串
            if (token == null || token.trim().isEmpty()) {
                logger.warn("Token is null or empty when getting iat");
                return 0;
            }
            
            // 移除可能的令牌前缀
            if (token.startsWith(TOKEN_PREFIX)) {
                token = token.substring(TOKEN_PREFIX.length());
            }
            
            Claims claims = parseToken(token);
            return claims != null ? claims.getIssuedAt().getTime() / 1000 : 0;
        } catch (Exception e) {
            logger.error("Failed to get iat from token: {}", e.getMessage());
            return 0;
        }
    }

    /**
     * 验证token是否有效
     */
    public static boolean verify(String token) {
        try {
            // 检查token是否为null或空字符串
            if (token == null || token.trim().isEmpty()) {
                logger.warn("Token is null or empty when verifying");
                return false;
            }
            
            // 移除可能的令牌前缀
            if (token.startsWith(TOKEN_PREFIX)) {
                token = token.substring(TOKEN_PREFIX.length());
            }
            
            // 解析token并验证签名和过期时间
            Jwts.parserBuilder()
                .setSigningKey(SECRET_KEY)
                .build()
                .parseClaimsJws(token);
            return true;
        } catch (Exception e) {
            logger.error("Token verification failed: {}", e.getMessage());
            return false;
        }
    }

    /**
     * 从token中获取过期时间
     */
    public static long getExp(String token) {
        try {
            // 检查token是否为null或空字符串
            if (token == null || token.trim().isEmpty()) {
                logger.warn("Token is null or empty when getting exp");
                return 0;
            }
            
            // 移除可能的令牌前缀
            if (token.startsWith(TOKEN_PREFIX)) {
                token = token.substring(TOKEN_PREFIX.length());
            }
            
            Claims claims = parseToken(token);
            return claims != null ? claims.getExpiration().getTime() / 1000 : 0;
        } catch (Exception e) {
            logger.error("Failed to get exp from token: {}", e.getMessage());
            return 0;
        }
    }

    /**
     * 生成JWT token
     */
    public static String sign(String userId, String account, Integer expireMinutes) {
        try {
            // 设置过期时间
            long now = System.currentTimeMillis();
            Date expireDate = new Date(now + expireMinutes * 60 * 1000);
            
            // 设置token的claims
            Map<String, Object> claims = new HashMap<>();
            claims.put("userId", userId);
            claims.put("account", account);
            
            // 生成token
            String token = Jwts.builder()
                .setClaims(claims)
                .setIssuedAt(new Date(now))
                .setExpiration(expireDate)
                .signWith(SECRET_KEY, SignatureAlgorithm.HS512)
                .compact();
            
            return token;
        } catch (Exception e) {
            logger.error("Failed to generate token: {}", e.getMessage());
            return null;
        }
    }
    
    /**
     * 解析token获取claims
     */
    private static Claims parseToken(String token) {
        try {
            return Jwts.parserBuilder()
                .setSigningKey(SECRET_KEY)
                .build()
                .parseClaimsJws(token)
                .getBody();
        } catch (Exception e) {
            logger.error("Failed to parse token: {}", e.getMessage());
            return null;
        }
    }
}