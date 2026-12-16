package com.iflytek.itsc.auth.resource.manager.domain.dto;

import lombok.Data;

import java.io.Serializable;
import java.util.Date;
import java.util.List;

/**
 * 部门详情
 */
@Data
public class SysDepartmentDTO implements Serializable {
    private static final long serialVersionUID = -5182736451902837461L;

    private Long deptId;

    /**
     * 工作空间id
     */
    private Long workSpaceId;

    /**
     * 工作空间名称
     */
    private String workSpaceName;

    /**
     * 父部门id
     */
    private Long parentId;

    /**
     * 父部门名称
     */
    private String parentDeptName;

    /**
     * 部门名称
     */
    private String deptName;

    /**
     * 部门编码
     */
    private String deptCode;

    /**
     * 描述
     */
    private String remark;

    /**
     * 序号
     */
    private Integer sortNum;

    /**
     * 是否有效
     */
    private Boolean isvalid;

    private Date createTime;

    private Date modifyTime;

    /**
     * 部门人数
     */
    private Integer userCount;

    /**
     * 部门绑定角色数
     */
    private Integer roleCount;

    /**
     * 绑定的用户id
     */
    private List<Long> userIds;

    /**
     * 绑定的角色id
     */
    private List<Long> roleIds;
}
