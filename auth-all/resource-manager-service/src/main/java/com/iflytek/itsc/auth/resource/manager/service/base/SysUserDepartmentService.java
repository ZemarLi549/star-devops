package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserDepartmentEntity;

import java.util.Collection;
import java.util.List;

public interface SysUserDepartmentService extends MPJBaseService<SysUserDepartmentEntity> {

    /**
     * 查询部门下的成员关系
     */
    List<SysUserDepartmentEntity> listByDeptId(Long deptId);

    /**
     * 查询多个部门下的成员关系
     */
    List<SysUserDepartmentEntity> listByDeptIds(Collection<Long> deptIds);

    /**
     * 查询用户的部门关系
     */
    List<SysUserDepartmentEntity> listByUserId(Long userId);

    /**
     * 查询多个用户的部门关系
     */
    List<SysUserDepartmentEntity> listByUserIds(Collection<Long> userIds);

    /**
     * 查询用户所属部门id
     */
    List<Long> listDeptIdsByUserId(Long userId);

    /**
     * 查询部门下的用户id
     */
    List<Long> listUserIdsByDeptId(Long deptId);

    /**
     * 查询多个部门下的用户id
     */
    List<Long> listUserIdsByDeptIds(Collection<Long> deptIds);

    /**
     * 新增人员绑定
     */
    void insert(Long userId, Long deptId, Boolean isMain);

    /**
     * 删除部门的全部人员绑定
     */
    void deleteByDeptId(Long deptId);

    /**
     * 删除部门的全部人员绑定
     */
    void deleteByDeptIds(Collection<Long> deptIds);

    /**
     * 删除用户的全部部门绑定
     */
    void deleteByUserId(Long userId);
}
