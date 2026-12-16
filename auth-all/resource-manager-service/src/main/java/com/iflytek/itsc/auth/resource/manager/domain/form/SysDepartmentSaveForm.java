package com.iflytek.itsc.auth.resource.manager.domain.form;

import com.iflytek.itsc.auth.resource.manager.domain.validator.group.AddGroup;
import com.iflytek.itsc.auth.resource.manager.domain.validator.group.DeleteGroup;
import com.iflytek.itsc.auth.resource.manager.domain.validator.group.UpdateGroup;
import lombok.Data;
import org.hibernate.validator.constraints.Length;

import javax.validation.Valid;
import javax.validation.constraints.NotBlank;
import javax.validation.constraints.NotNull;
import java.io.Serializable;

/**
 * 部门保存表单
 */
@Data
@Valid
public class SysDepartmentSaveForm implements Serializable {
    private static final long serialVersionUID = -7311564902873154602L;

    /**
     * 部门id
     */
    @NotNull(message = "部门id不能为空", groups = {UpdateGroup.class, DeleteGroup.class})
    private Long deptId;

    /**
     * 工作空间id
     */
    @NotNull(message = "工作空间id不能为空", groups = {AddGroup.class})
    private Long workSpaceId;

    /**
     * 父部门id，0为根部门
     */
    private Long parentId;

    /**
     * 部门名称
     */
    @NotBlank(message = "部门名称不能为空")
    @Length(max = 100, message = "部门名称长度不能超过100")
    private String deptName;

    /**
     * 部门编码
     */
    @Length(max = 100, message = "部门编码长度不能超过100")
    private String deptCode;

    /**
     * 描述
     */
    @Length(max = 200, message = "描述长度不能超过200")
    private String remark;

    /**
     * 序号
     */
    private Integer sortNum;
}
