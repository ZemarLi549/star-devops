package com.iflytek.itsc.auth.resource.manager.domain.dto;

import lombok.Data;

import java.io.Serializable;

/**
 * 用户的有效角色及其**来源**（用户组 / 部门 / 直接绑定）
 */
@Data
public class EffectiveRoleDTO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long roleId;

    private String roleName;

    /** GROUP / DEPARTMENT / DIRECT */
    private String source;

    /** 来源名称（组名 / 部门名 / 空） */
    private String sourceName;
}
