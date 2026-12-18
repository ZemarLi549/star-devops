package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.AuthUserGroupMapper;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupService;
import org.springframework.stereotype.Service;

import java.util.Collection;
import java.util.Collections;
import java.util.List;

@Service("authUserGroupService")
public class AuthUserGroupServiceImpl extends MPJBaseServiceImpl<AuthUserGroupMapper, AuthUserGroupEntity>
        implements AuthUserGroupService {

    @Override
    public List<AuthUserGroupEntity> listGroupsByIds(Collection<Long> groupIds) {
        if (groupIds == null || groupIds.isEmpty()) {
            return Collections.emptyList();
        }
        LambdaQueryWrapper<AuthUserGroupEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(AuthUserGroupEntity::getGroupId, groupIds);
        return this.list(wrapper);
    }

    @Override
    public boolean existsByCode(String groupCode, Long excludeGroupId) {
        LambdaQueryWrapper<AuthUserGroupEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(AuthUserGroupEntity::getGroupCode, groupCode);
        if (excludeGroupId != null) {
            wrapper.ne(AuthUserGroupEntity::getGroupId, excludeGroupId);
        }
        return this.count(wrapper) > 0;
    }
}
