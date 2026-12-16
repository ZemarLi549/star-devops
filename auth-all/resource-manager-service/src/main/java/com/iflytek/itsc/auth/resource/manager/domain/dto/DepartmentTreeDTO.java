package com.iflytek.itsc.auth.resource.manager.domain.dto;

import lombok.Data;

import java.util.List;

/**
 * 部门树节点
 */
@Data
public class DepartmentTreeDTO {

    private Long deptId;

    /**
     * 工作空间id
     */
    private Long workSpaceId;

    /**
     * 父部门id
     */
    private Long parentId;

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

    /**
     * 是否选中
     */
    private boolean isselect;

    /**
     * 部门人数
     */
    private Integer userCount;

    /**
     * 部门绑定角色数
     */
    private Integer roleCount;

    private List<DepartmentTreeDTO> child;
}
