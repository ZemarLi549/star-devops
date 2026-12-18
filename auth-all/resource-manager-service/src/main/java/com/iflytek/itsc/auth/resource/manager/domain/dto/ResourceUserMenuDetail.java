package com.iflytek.itsc.auth.resource.manager.domain.dto;

import lombok.Data;

import java.io.Serializable;
import java.util.List;

/**
 * @author xdkong2
 * @date 2023/12/12
 * @desc 菜单树
 **/
@Data
public class ResourceUserMenuDetail implements Serializable {
    private static final long serialVersionUID = 5541250965893298849L;
    /**
     * 模块标识
     */
    private String module;
    /**
     * 菜单id
     */
    private String menuId;
    /**
     * 菜单名称
     */
    private String menuName;
    /**
     * 父id
     */
    private String parentId;
    /**
     * 菜单地址
     */
    private String menuPath;
    /**
     * 图标
     */
    private String icon;
    /**
     * 是否菜单分组
     */
    private boolean isgroup;
    /**
     * 是否菜单
     */
    private boolean ismenu;
    /**
     * 是否外链
     */
    private boolean isoutlink;
    /**
     * 序号
     */
    private Integer sortNum;
    /**
     * 子集
     */
    private List<ResourceUserMenuDetail> children;
    /**
     * 本菜单下的按钮（接口权限点）：method + path。
     *
     * 数据来自 auth_menu_resource，角色通过 auth_role_menu 关联菜单后自动获得。
     * 之前这个字段不存在 —— 菜单接口只返回菜单，按钮权限在运行时**取不到**，
     * 前端没法做按钮级控制，后端也没法据此判权限。
     */
    private List<ResourceUserApi> resources;
}
