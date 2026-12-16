package com.iflytek.itsc.auth.service.util;

import com.iflytek.itsc.util.security.PasswordUtils;

/**
 * 本地版本的HMacUtil类，用于解决外部依赖缺失问题
 * 这个是一个简化版，提供所需的加密功能
 *
 * <p>口令散列的实际算法统一由 {@link PasswordUtils} 提供，避免登录校验与
 * 账号写入使用两套不同的算法。</p>
 */
public class HMacUtil {

    /**
     * 使用MD5算法对字符串进行哈希计算
     * 这个是一个简化实现，用于替代外部依赖的HMacUtil.hMacMd5方法
     */
    public static String hMacMd5(String input) {
        return PasswordUtils.md5(input);
    }
}
