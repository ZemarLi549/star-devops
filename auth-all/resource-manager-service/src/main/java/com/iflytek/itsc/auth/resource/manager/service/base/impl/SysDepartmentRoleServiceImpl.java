package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.SysDepartmentRoleMapper;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserDepartmentService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import lombok.extern.slf4j.Slf4j;

import java.util.Collection;
import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;

@Service("sysDepartmentRoleService")
@Slf4j
public class SysDepartmentRoleServiceImpl extends MPJBaseServiceImpl<SysDepartmentRoleMapper, SysDepartmentRoleEntity>
        implements SysDepartmentRoleService {

    @Autowired
    private SysUserDepartmentService sysUserDepartmentService;

    @Override
    public List<SysDepartmentRoleEntity> listByDeptId(Long deptId) {
        return this.lambdaQuery()
                .eq(SysDepartmentRoleEntity::getDeptId, deptId)
                .list();
    }

    @Override
    public List<SysDepartmentRoleEntity> listByDeptIds(Collection<Long> deptIds) {
        if (deptIds == null || deptIds.isEmpty()) {
            return Collections.emptyList();
        }
        return this.lambdaQuery()
                .in(SysDepartmentRoleEntity::getDeptId, deptIds)
                .list();
    }

    @Override
    public List<SysDepartmentRoleEntity> listByRoleId(Long roleId) {
        return this.lambdaQuery()
                .eq(SysDepartmentRoleEntity::getRoleId, roleId)
                .list();
    }

    @Override
    public List<SysDepartmentRoleEntity> listByRoleIds(Collection<Long> roleIds) {
        if (roleIds == null || roleIds.isEmpty()) {
            return Collections.emptyList();
        }
        return this.lambdaQuery()
                .in(SysDepartmentRoleEntity::getRoleId, roleIds)
                .list();
    }

    @Override
    public List<SysDepartmentRoleEntity> listByUserId(Long userId) {
        List<SysUserDepartmentEntity> userDepartments = sysUserDepartmentService.listByUserId(userId);
        if (userDepartments.isEmpty()) {
            return Collections.emptyList();
        }
        List<Long> deptIds = userDepartments.stream()
                .map(SysUserDepartmentEntity::getDeptId)
                .collect(Collectors.toList());
        List<SysDepartmentRoleEntity> result = this.listByDeptIds(deptIds);
        return result;
    }

    @Override
    public List<Long> listRoleIdsByUserId(Long userId) {
        return this.listByUserId(userId).stream()
                .map(SysDepartmentRoleEntity::getRoleId)
                .distinct()
                .collect(Collectors.toList());
    }

    @Override
    public void insert(Long deptId, Long roleId, Long workSpaceId) {
        SysDepartmentRoleEntity entity = new SysDepartmentRoleEntity();
        entity.setDeptId(deptId);
        entity.setRoleId(roleId);
        entity.setWorkSpaceId(workSpaceId);
        entity.setCreateTime(new Date());
        this.save(entity);
    }

    @Override
    public void deleteByDeptId(Long deptId) {
        LambdaQueryWrapper<SysDepartmentRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDepartmentRoleEntity::getDeptId, deptId);
        this.remove(wrapper);
    }

    @Override
    public void deleteByDeptIds(Collection<Long> deptIds) {
        if (deptIds == null || deptIds.isEmpty()) {
            return;
        }
        LambdaQueryWrapper<SysDepartmentRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(SysDepartmentRoleEntity::getDeptId, deptIds);
        this.remove(wrapper);
    }

    @Override
    public void deleteByRoleId(Long roleId) {
        LambdaQueryWrapper<SysDepartmentRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDepartmentRoleEntity::getRoleId, roleId);
        this.remove(wrapper);
    }
}
