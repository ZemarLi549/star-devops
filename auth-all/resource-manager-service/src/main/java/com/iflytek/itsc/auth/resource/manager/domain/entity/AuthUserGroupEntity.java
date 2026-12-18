package com.iflytek.itsc.auth.resource.manager.domain.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serializable;
import java.util.Date;

/**
 * 用户组表
 *
 * 用户组是「横向组织」（岗位/小队）：组上绑角色，组员入组即得角色。
 * 权限来源优先级：用户组(1) > 部门继承(2) > 用户直绑(3)。
 */
@Data
@TableName("auth_user_group")
public class AuthUserGroupEntity implements Serializable {
    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.AUTO)
    private Long groupId;

    /** 编码（程序里用） */
    private String groupCode;

    /** 显示名 */
    private String groupName;

    /** 工作空间id（暂时只用内置空间） */
    private Long workSpaceId;

    /** 备注 */
    private String remark;

    /** 是否有效 */
    private Boolean isvalid;

    private Long createUser;

    private Date createTime;

    private Long modifyUser;

    private Date modifyTime;
}
