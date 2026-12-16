package com.iflytek.itsc.auth.resource.manager.common.utils;

import com.baomidou.mybatisplus.core.conditions.Wrapper;
import com.baomidou.mybatisplus.extension.conditions.ChainWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.baomidou.mybatisplus.extension.service.IService;

import java.util.List;

/**
 * 跨数据库方言兼容工具。
 *
 * <p>MySQL 的 {@code limit 1} 在 Oracle / 达梦 上无法执行。这里统一借助 MyBatis-Plus 的分页插件
 * 取第一条记录：插件会根据数据源 URL 自动识别方言（MySQL 生成 {@code LIMIT}，Oracle 生成
 * {@code ROWNUM} 分页），因此同一份代码可以在 MySQL 与 Oracle 上运行。</p>
 *
 * @author xdkong2
 * @date 2025/12/13
 * @desc
 **/
public class DbDialectUtils {

    private DbDialectUtils() {
    }

    /**
     * 查询首条记录，无结果时返回 null。
     *
     * @param service 数据服务
     * @param wrapper 查询条件
     * @param <T>     实体类型
     * @return 首条记录，不存在返回 null
     */
    public static <T> T firstOrNull(IService<T> service, Wrapper<T> wrapper) {
        // size=1 且不需要 count，由分页插件按当前数据源方言生成 limit / rownum
        Page<T> page = service.page(new Page<>(1, 1, false), unwrap(wrapper));
        List<T> records = page.getRecords();
        if (records == null || records.isEmpty()) {
            return null;
        }
        return records.get(0);
    }

    /**
     * IService.lambdaQuery() 返回的是链式包装器（QueryChainWrapper），它的 sqlFirst 等属性
     * 不支持直接参与 SQL 拼装，这里取出真正的 Wrapper。
     */
    private static <T> Wrapper<T> unwrap(Wrapper<T> wrapper) {
        if (wrapper instanceof ChainWrapper) {
            Object real = ((ChainWrapper<?>) wrapper).getWrapper();
            if (real instanceof Wrapper) {
                @SuppressWarnings("unchecked")
                Wrapper<T> casted = (Wrapper<T>) real;
                return casted;
            }
        }
        return wrapper;
    }
}
