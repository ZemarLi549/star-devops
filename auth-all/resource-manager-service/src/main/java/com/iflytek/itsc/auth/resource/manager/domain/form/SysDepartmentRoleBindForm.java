package com.iflytek.itsc.auth.resource.manager.domain.form;

import lombok.Data;

import javax.validation.Valid;
import javax.validation.constraints.NotNull;
import java.io.Serializable;
import java.util.List;

/**
 * 部门角色绑定表单
 */
@Data
@Valid
public class SysDepartmentRoleBindForm implements Serializable {
    private static final long serialVersionUID = -6217843902745102833L;

    /**
     * 部门id
     */
    @NotNull(message = "部门id不能为空")
    private Long deptId;

    /**
     * 绑定的角色id列表，为空表示清空该部门角色
     */
    private List<Long> roleIds;
}
