package com.iflytek.itsc.auth.resource.manager.domain.form;

import lombok.Data;

import javax.validation.Valid;
import javax.validation.constraints.NotNull;
import java.io.Serializable;
import java.util.List;

/**
 * 部门人员绑定表单
 */
@Data
@Valid
public class SysDepartmentUserBindForm implements Serializable {
    private static final long serialVersionUID = -2846927351468293471L;

    /**
     * 部门id
     */
    @NotNull(message = "部门id不能为空")
    private Long deptId;

    /**
     * 绑定的用户id列表，为空表示清空该部门人员
     */
    private List<Long> userIds;
}
