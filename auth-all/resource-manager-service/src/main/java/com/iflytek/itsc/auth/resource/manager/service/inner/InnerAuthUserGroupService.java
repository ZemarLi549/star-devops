package com.iflytek.itsc.auth.resource.manager.service.inner;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.iflytek.itsc.auth.resource.manager.domain.dto.AuthUserGroupDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.AuthUserGroupDetailDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.EffectiveRoleDTO;
import com.iflytek.itsc.auth.resource.manager.domain.form.AuthUserGroupAssignForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.AuthUserGroupForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.CopyPermissionForm;
import com.iflytek.itsc.auth.resource.manager.domain.vo.AuthUserGroupQueryParam;

import java.util.List;
import java.util.Map;

/**
 * 用户组（横向组织：组上绑角色，组员入组即得权限）
 */
public interface InnerAuthUserGroupService {

    /** 分页查询 */
    Page<AuthUserGroupDTO> page(AuthUserGroupQueryParam param);

    /** 详情（含成员与角色） */
    AuthUserGroupDetailDTO detail(Long groupId);

    /** 新建 */
    void insert(AuthUserGroupForm form);

    /** 修改（含成员与角色的整体覆盖） */
    void update(AuthUserGroupForm form);

    /** 删除 */
    void delete(Long groupId);

    /** 加/减成员 */
    void assignUser(AuthUserGroupAssignForm form);

    /** 绑定角色（覆盖） */
    void assignRole(AuthUserGroupAssignForm form);

    /**
     * 用户的有效角色及其来源。
     * 优先级：用户组(1) > 部门继承(2) > 直接绑定(3)
     */
    List<EffectiveRoleDTO> listEffectiveRoles(Long userId);

    /** 一键复制他人权限 */
    Map<String, Object> copyPermission(CopyPermissionForm form);
}
