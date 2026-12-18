package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupMemberEntity;

import java.util.Collection;
import java.util.List;

public interface AuthUserGroupMemberService extends MPJBaseService<AuthUserGroupMemberEntity> {

    /** 组成员列表 */
    List<AuthUserGroupMemberEntity> listByGroupId(Long groupId);

    /** 用户所在的所有组id */
    List<Long> listGroupIdsByUserId(Long userId);

    /** 批量查用户id → 组id 列表 */
    List<AuthUserGroupMemberEntity> listByUserIds(Collection<Long> userIds);

    /** 删除整个组的成员 */
    void deleteByGroupId(Long groupId);

    /** 从组里移除成员 */
    void deleteByGroupIdAndUserIds(Long groupId, Collection<Long> userIds);

    /** 从指定的一批组里移除这些用户（复制权限时用） */
    void deleteByGroupIdsAndUserIds(Collection<Long> groupIds, Collection<Long> userIds);

    /** 删除用户的全部组关系 */
    void deleteByUserIds(Collection<Long> userIds);
}
