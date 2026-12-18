package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupRoleEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.AuthUserGroupRoleMapper;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupRoleService;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Service("authUserGroupRoleService")
public class AuthUserGroupRoleServiceImpl
        extends MPJBaseServiceImpl<AuthUserGroupRoleMapper, AuthUserGroupRoleEntity>
        implements AuthUserGroupRoleService {

    @Override
    public List<AuthUserGroupRoleEntity> listByGroupId(Long groupId) {
        LambdaQueryWrapper<AuthUserGroupRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(AuthUserGroupRoleEntity::getGroupId, groupId);
        return this.list(wrapper);
    }

    @Override
    public List<Long> listRoleIdsByGroupIds(Collection<Long> groupIds) {
        if (groupIds == null || groupIds.isEmpty()) {
            return Collections.emptyList();
        }
        LambdaQueryWrapper<AuthUserGroupRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupRoleEntity::getGroupId, groupIds);
        return this.list(wrapper).stream()
                .map(AuthUserGroupRoleEntity::getRoleId).distinct().collect(Collectors.toList());
    }

    @Override
    public Map<Long, List<Long>> listGroupRoleMap(Collection<Long> groupIds) {
        Map<Long, List<Long>> map = new LinkedHashMap<>();
        if (groupIds == null || groupIds.isEmpty()) {
            return map;
        }
        LambdaQueryWrapper<AuthUserGroupRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupRoleEntity::getGroupId, groupIds);
        for (AuthUserGroupRoleEntity e : this.list(wrapper)) {
            map.computeIfAbsent(e.getGroupId(), k -> new ArrayList<>()).add(e.getRoleId());
        }
        return map;
    }

    @Override
    public void deleteByGroupId(Long groupId) {
        LambdaQueryWrapper<AuthUserGroupRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(AuthUserGroupRoleEntity::getGroupId, groupId);
        this.remove(wrapper);
    }

    @Override
    public void deleteByGroupIds(Collection<Long> groupIds) {
        if (groupIds == null || groupIds.isEmpty()) {
            return;
        }
        LambdaQueryWrapper<AuthUserGroupRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupRoleEntity::getGroupId, groupIds);
        this.remove(wrapper);
    }
}
