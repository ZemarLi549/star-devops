package com.iflytek.itsc.auth.resource.manager.domain.dto;

import lombok.Data;

import java.io.Serializable;
import java.util.Date;
import java.util.List;

/**
 * 用户组详情
 */
@Data
public class AuthUserGroupDetailDTO implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long groupId;

    private String groupCode;

    private String groupName;

    private String remark;

    private Boolean isvalid;

    private List<Long> userIds;

    private List<String> userNames;

    private List<Long> roleIds;

    private List<String> roleNames;

    private Date createTime;

    private Date modifyTime;
}
