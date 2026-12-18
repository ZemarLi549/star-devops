package com.iflytek.itsc.auth.resource.manager.domain.form;

import lombok.Data;

import java.io.Serializable;
import java.util.List;

/**
 * 用户组成员/角色调整表单
 */
@Data
public class AuthUserGroupAssignForm implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long groupId;

    /** 用户id列表 */
    private List<Long> userIds;

    /** 角色id列表 */
    private List<Long> roleIds;

    /** true=加入，false=移出（仅对 userIds 生效） */
    private Boolean add;
}
