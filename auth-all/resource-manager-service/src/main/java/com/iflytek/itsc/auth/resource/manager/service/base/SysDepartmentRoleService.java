package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentRoleEntity;

import java.util.Collection;
import java.util.List;

public interface SysDepartmentRoleService extends MPJBaseService<SysDepartmentRoleEntity> {

    /**
     * 查询部门绑定的角色
     */
    List<SysDepartmentRoleEntity> listByDeptId(Long deptId);

    /**
     * 查询多个部门绑定的角色
     */
    List<SysDepartmentRoleEntity> listByDeptIds(Collection<Long> deptIds);

    /**
     * 查询绑定指定角色的部门
     */
    List<SysDepartmentRoleEntity> listByRoleId(Long roleId);

    /**
     * 查询绑定指定角色集合的部门
     */
    List<SysDepartmentRoleEntity> listByRoleIds(Collection<Long> roleIds);

    /**
     * 查询用户通过部门继承到的角色关系
     */
    List<SysDepartmentRoleEntity> listByUserId(Long userId);

    /**
     * 查询用户通过部门继承到的角色id
     */
    List<Long> listRoleIdsByUserId(Long userId);

    /**
     * 新增部门角色绑定
     */
    void insert(Long deptId, Long roleId, Long workSpaceId);

    /**
     * 删除部门的全部角色绑定
     */
    void deleteByDeptId(Long deptId);

    /**
     * 删除部门的全部角色绑定
     */
    void deleteByDeptIds(Collection<Long> deptIds);

    /**
     * 删除角色的全部部门绑定
     */
    void deleteByRoleId(Long roleId);
}
