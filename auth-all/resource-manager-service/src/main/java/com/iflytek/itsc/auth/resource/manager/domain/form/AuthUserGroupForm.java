package com.iflytek.itsc.auth.resource.manager.domain.form;

import lombok.Data;

import java.io.Serializable;
import java.util.List;

/**
 * 用户组新增/修改表单
 */
@Data
public class AuthUserGroupForm implements Serializable {
    private static final long serialVersionUID = 1L;

    /** 修改时必填 */
    private Long groupId;

    /** 编码（新增时必填，修改时忽略） */
    private String groupCode;

    /** 名称 */
    private String groupName;

    private String remark;

    /** 绑定的角色id */
    private List<Long> roleIds;

    /** 绑定的成员用户id */
    private List<Long> userIds;

    /** 工作空间id */
    private Long workSpaceId;
}
