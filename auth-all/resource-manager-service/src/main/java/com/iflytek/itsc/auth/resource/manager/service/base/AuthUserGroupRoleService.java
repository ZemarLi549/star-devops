package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupRoleEntity;

import java.util.Collection;
import java.util.List;

public interface AuthUserGroupRoleService extends MPJBaseService<AuthUserGroupRoleEntity> {

    List<AuthUserGroupRoleEntity> listByGroupId(Long groupId);

    /** 这些组绑定的角色id（去重） */
    List<Long> listRoleIdsByGroupIds(Collection<Long> groupIds);

    /** 组 → 角色 的映射 */
    java.util.Map<Long, List<Long>> listGroupRoleMap(Collection<Long> groupIds);

    void deleteByGroupId(Long groupId);

    void deleteByGroupIds(Collection<Long> groupIds);
}
