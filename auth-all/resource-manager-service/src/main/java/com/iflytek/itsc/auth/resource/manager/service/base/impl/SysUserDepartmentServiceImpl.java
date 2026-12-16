package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.SysUserDepartmentMapper;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserDepartmentService;
import org.springframework.stereotype.Service;

import java.util.Collection;
import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;

@Service("sysUserDepartmentService")
public class SysUserDepartmentServiceImpl extends MPJBaseServiceImpl<SysUserDepartmentMapper, SysUserDepartmentEntity>
        implements SysUserDepartmentService {

    @Override
    public List<SysUserDepartmentEntity> listByDeptId(Long deptId) {
        return this.lambdaQuery()
                .eq(SysUserDepartmentEntity::getDeptId, deptId)
                .list();
    }

    @Override
    public List<SysUserDepartmentEntity> listByDeptIds(Collection<Long> deptIds) {
        if (deptIds == null || deptIds.isEmpty()) {
            return java.util.Collections.emptyList();
        }
        return this.lambdaQuery()
                .in(SysUserDepartmentEntity::getDeptId, deptIds)
                .list();
    }

    @Override
    public List<SysUserDepartmentEntity> listByUserId(Long userId) {
        return this.lambdaQuery()
                .eq(SysUserDepartmentEntity::getUserId, userId)
                .list();
    }

    @Override
    public List<SysUserDepartmentEntity> listByUserIds(Collection<Long> userIds) {
        if (userIds == null || userIds.isEmpty()) {
            return java.util.Collections.emptyList();
        }
        return this.lambdaQuery()
                .in(SysUserDepartmentEntity::getUserId, userIds)
                .list();
    }

    @Override
    public List<Long> listDeptIdsByUserId(Long userId) {
        return this.lambdaQuery()
                .eq(SysUserDepartmentEntity::getUserId, userId)
                .select(SysUserDepartmentEntity::getDeptId)
                .list()
                .stream()
                .map(SysUserDepartmentEntity::getDeptId)
                .collect(Collectors.toList());
    }

    @Override
    public List<Long> listUserIdsByDeptId(Long deptId) {
        return this.lambdaQuery()
                .eq(SysUserDepartmentEntity::getDeptId, deptId)
                .select(SysUserDepartmentEntity::getUserId)
                .list()
                .stream()
                .map(SysUserDepartmentEntity::getUserId)
                .collect(Collectors.toList());
    }

    @Override
    public List<Long> listUserIdsByDeptIds(Collection<Long> deptIds) {
        if (deptIds == null || deptIds.isEmpty()) {
            return java.util.Collections.emptyList();
        }
        return this.lambdaQuery()
                .in(SysUserDepartmentEntity::getDeptId, deptIds)
                .select(SysUserDepartmentEntity::getUserId)
                .list()
                .stream()
                .map(SysUserDepartmentEntity::getUserId)
                .distinct()
                .collect(Collectors.toList());
    }

    @Override
    public void insert(Long userId, Long deptId, Boolean isMain) {
        SysUserDepartmentEntity entity = new SysUserDepartmentEntity();
        entity.setUserId(userId);
        entity.setDeptId(deptId);
        entity.setIsMain(isMain != null && isMain);
        entity.setCreateTime(new Date());
        this.save(entity);
    }

    @Override
    public void deleteByDeptId(Long deptId) {
        LambdaQueryWrapper<SysUserDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUserDepartmentEntity::getDeptId, deptId);
        this.remove(wrapper);
    }

    @Override
    public void deleteByDeptIds(Collection<Long> deptIds) {
        if (deptIds == null || deptIds.isEmpty()) {
            return;
        }
        LambdaQueryWrapper<SysUserDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(SysUserDepartmentEntity::getDeptId, deptIds);
        this.remove(wrapper);
    }

    @Override
    public void deleteByUserId(Long userId) {
        LambdaQueryWrapper<SysUserDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUserDepartmentEntity::getUserId, userId);
        this.remove(wrapper);
    }
}
