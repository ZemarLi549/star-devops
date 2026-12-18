package com.iflytek.itsc.auth.resource.manager.domain.dto;

import lombok.Data;

import java.io.Serializable;
import java.util.Date;
import java.util.List;

/**
 * 用户组列表项
 */
@Data
public class AuthUserGroupDTO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long groupId;

    private String groupCode;

    private String groupName;

    private String remark;

    private Boolean isvalid;

    /** 成员数 */
    private Long userCount;

    /** 已绑定的角色名 */
    private List<String> roleNames;

    private Date createTime;

    private Date modifyTime;
}
