package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.SysDepartmentMapper;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserDepartmentService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Service("sysDepartmentService")
public class SysDepartmentServiceImpl extends MPJBaseServiceImpl<SysDepartmentMapper, SysDepartmentEntity>
        implements SysDepartmentService {

    @Autowired
    private SysUserDepartmentService sysUserDepartmentService;

    @Override
    public List<SysDepartmentEntity> listValid(Long workSpaceId) {
        LambdaQueryWrapper<SysDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDepartmentEntity::getIsvalid, true);
        if (workSpaceId != null) {
            wrapper.eq(SysDepartmentEntity::getWorkSpaceId, workSpaceId);
        }
        wrapper.orderByAsc(SysDepartmentEntity::getSortNum).orderByAsc(SysDepartmentEntity::getDeptId);
        return this.list(wrapper);
    }

    @Override
    public List<SysDepartmentEntity> listAllValid() {
        LambdaQueryWrapper<SysDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDepartmentEntity::getIsvalid, true)
                .orderByAsc(SysDepartmentEntity::getSortNum)
                .orderByAsc(SysDepartmentEntity::getDeptId);
        return this.list(wrapper);
    }

    @Override
    public List<SysDepartmentEntity> listChildren(Long deptId) {
        return this.lambdaQuery()
                .eq(SysDepartmentEntity::getParentId, deptId)
                .eq(SysDepartmentEntity::getIsvalid, true)
                .orderByAsc(SysDepartmentEntity::getSortNum)
                .orderByAsc(SysDepartmentEntity::getDeptId)
                .list();
    }

    @Override
    public List<SysDepartmentEntity> listByUserId(Long userId) {
        List<Long> deptIds = sysUserDepartmentService.listDeptIdsByUserId(userId);
        if (deptIds.isEmpty()) {
            return new ArrayList<>();
        }
        return this.lambdaQuery()
                .in(SysDepartmentEntity::getDeptId, deptIds)
                .eq(SysDepartmentEntity::getIsvalid, true)
                .orderByAsc(SysDepartmentEntity::getSortNum)
                .orderByAsc(SysDepartmentEntity::getDeptId)
                .list();
    }

    @Override
    public long countByName(Long workSpaceId, Long parentId, String deptName, Long excludeDeptId) {
        LambdaQueryWrapper<SysDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDepartmentEntity::getWorkSpaceId, workSpaceId)
                .eq(SysDepartmentEntity::getParentId, parentId)
                .eq(SysDepartmentEntity::getDeptName, deptName);
        if (excludeDeptId != null) {
            wrapper.ne(SysDepartmentEntity::getDeptId, excludeDeptId);
        }
        return this.count(wrapper);
    }

    @Override
    public void deleteByIds(Collection<Long> deptIds) {
        if (deptIds == null || deptIds.isEmpty()) {
            return;
        }
        // 先收集所有需要删除的部门（含下级），再统一删除
        Set<Long> allDeptIds = new HashSet<>();
        for (Long deptId : deptIds) {
            if (allDeptIds.add(deptId)) {
                collectChildren(deptId, allDeptIds);
            }
        }
        LambdaQueryWrapper<SysDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(SysDepartmentEntity::getDeptId, allDeptIds);
        this.remove(wrapper);
    }

    /**
     * 递归收集下级部门id
     */
    private void collectChildren(Long deptId, Set<Long> allDeptIds) {
        for (SysDepartmentEntity child : this.listChildren(deptId)) {
            if (allDeptIds.add(child.getDeptId())) {
                collectChildren(child.getDeptId(), allDeptIds);
            }
        }
    }
}
