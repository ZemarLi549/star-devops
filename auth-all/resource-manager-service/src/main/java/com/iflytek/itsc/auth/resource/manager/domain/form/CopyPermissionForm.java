package com.iflytek.itsc.auth.resource.manager.domain.form;

import lombok.Data;

import java.io.Serializable;
import java.util.List;

/**
 * 一键复制用户权限
 */
@Data
public class CopyPermissionForm implements Serializable {
    private static final long serialVersionUID = 1L;

    /** 权限来源用户id */
    private Long sourceUserId;

    /** 目标用户id列表 */
    private List<Long> targetUserIds;

    /** true=清空目标原有授权后覆盖；false=合并 */
    private Boolean overwrite = true;

    /** 复制哪些来源：group / department / role（空=全部） */
    private List<String> copyScope;

    /** 工作空间id */
    private Long workSpaceId;
}
