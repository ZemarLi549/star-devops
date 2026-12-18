package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupEntity;

import java.util.Collection;
import java.util.List;

public interface AuthUserGroupService extends MPJBaseService<AuthUserGroupEntity> {

    /** 按 id 列表查组 */
    List<AuthUserGroupEntity> listByIds(Collection<Long> groupIds);

    /** 按用户 id 查他所在的组 */
    List<AuthUserGroupEntity> listByUserId(Long userId);

    /** 编码是否已存在 */
    boolean existsByCode(String groupCode, Long excludeGroupId);
}
