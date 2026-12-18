package com.iflytek.itsc.auth.resource.manager.service.base;

import com.github.yulichang.base.MPJBaseService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupEntity;

import java.util.Collection;
import java.util.List;

public interface AuthUserGroupService extends MPJBaseService<AuthUserGroupEntity> {

    /** 按 id 列表查组 */
    List<AuthUserGroupEntity> listGroupsByIds(Collection<Long> groupIds);

    /** 编码是否已存在 */
    boolean existsByCode(String groupCode, Long excludeGroupId);
}
