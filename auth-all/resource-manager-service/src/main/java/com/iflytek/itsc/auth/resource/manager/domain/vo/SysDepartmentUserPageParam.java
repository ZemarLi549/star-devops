package com.iflytek.itsc.auth.resource.manager.domain.vo;

import lombok.Data;

import javax.validation.constraints.NotNull;

/**
 * 部门成员分页查询参数
 */
@Data
public class SysDepartmentUserPageParam extends BasePageParam {
    /**
     * 部门id
     */
    @NotNull(message = "部门id不能为空")
    private Long deptId;
}
