package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupMemberEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.AuthUserGroupMemberMapper;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupMemberService;
import org.springframework.stereotype.Service;

import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

@Service("authUserGroupMemberService")
public class AuthUserGroupMemberServiceImpl
        extends MPJBaseServiceImpl<AuthUserGroupMemberMapper, AuthUserGroupMemberEntity>
        implements AuthUserGroupMemberService {

    @Override
    public List<AuthUserGroupMemberEntity> listByGroupId(Long groupId) {
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(AuthUserGroupMemberEntity::getGroupId, groupId);
        return this.list(wrapper);
    }

    @Override
    public List<Long> listGroupIdsByUserId(Long userId) {
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(AuthUserGroupMemberEntity::getUserId, userId);
        return this.list(wrapper).stream()
                .map(AuthUserGroupMemberEntity::getGroupId).distinct().collect(Collectors.toList());
    }

    @Override
    public List<AuthUserGroupMemberEntity> listByUserIds(Collection<Long> userIds) {
        if (userIds == null || userIds.isEmpty()) {
            return Collections.emptyList();
        }
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupMemberEntity::getUserId, userIds);
        return this.list(wrapper);
    }

    @Override
    public void deleteByGroupId(Long groupId) {
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(AuthUserGroupMemberEntity::getGroupId, groupId);
        this.remove(wrapper);
    }

    @Override
    public void deleteByGroupIdAndUserIds(Long groupId, Collection<Long> userIds) {
        if (userIds == null || userIds.isEmpty()) {
            return;
        }
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        if (groupId != null) {
            wrapper.eq(AuthUserGroupMemberEntity::getGroupId, groupId);
        }
        wrapper.in(AuthUserGroupMemberEntity::getUserId, userIds);
        this.remove(wrapper);
    }

    @Override
    public void deleteByGroupIdsAndUserIds(Collection<Long> groupIds, Collection<Long> userIds) {
        if (groupIds == null || groupIds.isEmpty() || userIds == null || userIds.isEmpty()) {
            return;
        }
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupMemberEntity::getGroupId, groupIds);
        wrapper.in(AuthUserGroupMemberEntity::getUserId, userIds);
        this.remove(wrapper);
    }

    @Override
    public void deleteByUserIds(Collection<Long> userIds) {
        if (userIds == null || userIds.isEmpty()) {
            return;
        }
        LambdaQueryWrapper<AuthUserGroupMemberEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupMemberEntity::getUserId, userIds);
        this.remove(wrapper);
    }
}
