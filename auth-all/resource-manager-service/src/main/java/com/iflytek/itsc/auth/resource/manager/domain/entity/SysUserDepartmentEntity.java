package com.iflytek.itsc.auth.resource.manager.domain.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serializable;
import java.util.Date;

/**
 * 用户部门关系（人员绑定部门）
 */
@Data
@TableName("auth_user_department")
public class SysUserDepartmentEntity implements Serializable {
    private static final long serialVersionUID = -9025316702774185623L;
    /**
     * 主键
     */
    @TableId(type = IdType.AUTO)
    private Long id;

    /**
     * 用户id
     */
    private Long userId;

    /**
     * 部门id
     */
    private Long deptId;

    /**
     * 是否主部门
     */
    private Boolean isMain;

    /**
     * 创建时间
     */
    private Date createTime;
}
