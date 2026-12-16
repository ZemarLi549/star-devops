package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysMenuResourceEntity;

import java.util.Collection;
import java.util.List;

public interface SysMenuResourceService extends MPJBaseService<SysMenuResourceEntity> {

    void deleteByMenuId(Long menuId);

    List<SysMenuResourceEntity> listByMenuId(Long menuId);

    void deleteByMenuIds(Collection<Long> menuIds);

    List<SysMenuResourceEntity> listByRoleId(Long roleId);

    /**
     * 查询多个角色对应的接口资源（用于直接绑定 + 部门继承的合并场景）
     */
    List<SysMenuResourceEntity> listByRoleIds(Collection<Long> roleIds);
}