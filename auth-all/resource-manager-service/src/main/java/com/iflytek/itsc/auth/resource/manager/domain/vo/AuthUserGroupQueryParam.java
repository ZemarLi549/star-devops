package com.iflytek.itsc.auth.resource.manager.domain.vo;

import lombok.Data;

import java.io.Serializable;

/**
 * 用户组分页查询参数
 */
@Data
public class AuthUserGroupQueryParam implements Serializable {
    private static final long serialVersionUID = 1L;

    /** 页码，从 1 开始 */
    private Long pageNo = 1L;

    /** 每页条数 */
    private Long pageSize = 20L;

    /** 组名（模糊） */
    private String groupName;

    /** 组编码（模糊） */
    private String groupCode;

    /** 工作空间id（暂时只用内置空间） */
    private Long workSpaceId;
}
