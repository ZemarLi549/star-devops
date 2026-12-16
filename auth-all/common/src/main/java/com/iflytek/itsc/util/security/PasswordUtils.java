package com.iflytek.itsc.util.security;

import java.security.MessageDigest;
import java.util.Date;
import java.security.NoSuchAlgorithmException;

/**
 * 口令散列校验工具。
 *
 * <p>历史上系统里并存两种口令散列算法：</p>
 * <ul>
 *   <li>{@code md5(明文)} —— 存量初始化数据以及登录校验使用；</li>
 *   <li>{@code hmacMd5(明文)} —— 用户新建 / 重置 / 修改口令时写入库。</li>
 * </ul>
 *
 * <p>两种算法生成的散列值不同，导致「通过管理端新建的用户无法登录」。
 * 这里在校验时同时兼容两种散列形式，保证存量数据与新写入的数据都能登录，
 * 且不会改变任何已存储的散列值。</p>
 */
public class PasswordUtils {

    private PasswordUtils() {
    }

    /**
     * 校验口令与库中散列是否匹配（兼容历史遗留的多种散列形式）。
     *
     * <p>系统里实际存在三种散列形式：</p>
     * <ol>
     *   <li>{@code md5(明文)} —— 登录校验使用，也是初始化脚本里的存量数据；</li>
     *   <li>{@code hmacMd5(明文)}；</li>
     *   <li>{@code hmacMd5(md5(明文).toLowerCase())} —— 用户新建 / 重置 / 修改口令时写入库。</li>
     * </ol>
     *
     * <p><b>另外要兼容「客户端已经自己散列过」的情况</b>：前端登录时做了
     * {@code md5(password)} 再提交（cps-basic-app-front/src/stores/modules/user.ts），
     * 所以后端收到的可能已经是散列值而不是明文。这时收到的值就等于库里的散列，
     * 直接比对即可 —— 否则浏览器登录会一直报「用户名或者密码错误」，
     * 而用 curl 传明文却能登进去。</p>
     *
     * @param rawPassword 明文口令，或客户端已散列过的值
     * @param storedHash  库中存储的散列值
     * @return 是否匹配
     */
    public static boolean matches(String rawPassword, String storedHash) {
        if (isBlank(rawPassword) || isBlank(storedHash)) {
            return false;
        }
        String normalized = storedHash.trim().toLowerCase();
        // 0. 客户端已自行散列：收到的值本身就是库里的散列
        if (rawPassword.trim().equalsIgnoreCase(storedHash.trim())) {
            return true;
        }
        // 1. md5(明文)
        if (md5(rawPassword).equals(normalized)) {
            return true;
        }
        // 2. hmacMd5(明文)
        if (equalsIgnoreCase(HMacUtil.hMacMd5(rawPassword), normalized)) {
            return true;
        }
        // 3. hmacMd5(md5(明文).toLowerCase())
        String md5Hex = md5(rawPassword).toLowerCase();
        return equalsIgnoreCase(HMacUtil.hMacMd5(md5Hex), normalized);
    }

    private static boolean equalsIgnoreCase(String value, String normalized) {
        return value != null && value.trim().toLowerCase().equals(normalized);
    }

    /**
     * 明文口令的 md5 散列（与登录校验、历史初始化数据保持一致）。
     */
    public static String md5(String rawPassword) {
        try {
            MessageDigest md = MessageDigest.getInstance("MD5");
            byte[] hashBytes = md.digest(rawPassword.getBytes());
            StringBuilder sb = new StringBuilder();
            for (byte b : hashBytes) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("MD5 algorithm not found", e);
        }
    }

    /**
     * 把时间截断到「整秒」，用于口令变更时间这类秒级精度的时间戳。
     *
     * <p>为什么必须截断：JWT 的 {@code iat} 声明只有秒级精度（签发时刻向下取整），
     * 而口令变更时间要和它做比较。如果直接写 {@code new Date()}：</p>
     * <ul>
     *   <li>MySQL 写 {@code datetime(0)} 列时对小数秒<b>四舍五入</b>
     *       （16:57:36.650 → 16:57:37），于是「变更时间」被推到下一秒；</li>
     *   <li>Oracle 的 {@code DATE} 则是<b>截断</b>（16:57:36.650 → 16:57:36）。</li>
     * </ul>
     * <p>两种数据库行为不一致，会让 MySQL 上「刚建号就登录」的用户拿到一个
     * 立刻被判为「签发于口令变更之前」的 token（登录后第一个请求就 401）。
     * 在写库前统一截断，MySQL / Oracle 行为就完全一致了。</p>
     */
    public static Date truncateToSecond(Date time) {
        if (time == null) {
            return null;
        }
        return new Date(time.getTime() / 1000L * 1000L);
    }

    private static boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
