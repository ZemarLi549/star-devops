package com.iflytek.itsc.auth.resource.manager.domain.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serializable;
import java.util.Date;

/**
 * 部门角色关系（部门绑定角色，部门内成员继承该角色权限）
 */
@Data
@TableName("auth_department_role")
public class SysDepartmentRoleEntity implements Serializable {
    private static final long serialVersionUID = -6302848190371645523L;
    /**
     * 主键
     */
    @TableId(type = IdType.AUTO)
    private Long id;

    /**
     * 部门id
     */
    private Long deptId;

    /**
     * 角色id
     */
    private Long roleId;

    /**
     * 工作空间id
     */
    private Long workSpaceId;

    /**
     * 数据范围：dept=本部门，dept_sub=本部门及子部门（默认）
     */
    private String scopeType;

    /**
     * 创建时间
     */
    private Date createTime;
}
