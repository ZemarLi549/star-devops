package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentEntity;

import java.util.Collection;
import java.util.List;

public interface SysDepartmentService extends MPJBaseService<SysDepartmentEntity> {

    /**
     * 查询工作空间下所有有效部门
     */
    List<SysDepartmentEntity> listValid(Long workSpaceId);

    /**
     * 查询所有有效部门
     */
    List<SysDepartmentEntity> listAllValid();

    /**
     * 查询直接下级部门
     */
    List<SysDepartmentEntity> listChildren(Long deptId);

    /**
     * 查询用户所属部门
     */
    List<SysDepartmentEntity> listByUserId(Long userId);

    /**
     * 统计同级同名称部门数量，用于重名校验
     */
    long countByName(Long workSpaceId, Long parentId, String deptName, Long excludeDeptId);

    /**
     * 删除部门及其所有下级部门
     */
    void deleteByIds(Collection<Long> deptIds);
}
