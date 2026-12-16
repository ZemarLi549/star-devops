package com.iflytek.itsc.auth.resource.manager.domain.vo;

import lombok.Data;

/**
 * 部门分页查询参数
 */
@Data
public class SysDepartmentPageParam extends BasePageParam {
    /**
     * 工作空间id
     */
    private Long workSpaceId;

    /**
     * 父部门id
     */
    private Long parentId;

    /**
     * 部门名称，模糊查询
     */
    private String deptName;
}
