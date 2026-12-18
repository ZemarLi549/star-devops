package com.iflytek.itsc.auth.resource.manager.adapter.controller;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.iflytek.itsc.auth.resource.manager.domain.dto.AuthUserGroupDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.AuthUserGroupDetailDTO;
import com.iflytek.itsc.auth.resource.manager.domain.form.AuthUserGroupAssignForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.AuthUserGroupForm;
import com.iflytek.itsc.auth.resource.manager.domain.vo.AuthUserGroupQueryParam;
import com.iflytek.itsc.auth.resource.manager.service.inner.InnerAuthUserGroupService;
import com.iflytek.itsc.web.response.RestResponse;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 用户组管理
 *
 * 用户组 = 横向组织（岗位/小队）：组上绑角色，组员入组即得角色。
 * 权限来源优先级：用户组(1) > 部门继承(2) > 直接绑定(3)。
 */
@RestController
@RequestMapping("/sys/user-group")
public class AuthUserGroupController {

    @Autowired
    private InnerAuthUserGroupService innerAuthUserGroupService;

    /** 分页查询用户组 */
    @PostMapping("/page")
    public RestResponse<Page<AuthUserGroupDTO>> page(@RequestBody AuthUserGroupQueryParam param) {
        return RestResponse.buildSuccess(innerAuthUserGroupService.page(param));
    }

    /** 用户组详情（含成员与角色） */
    @GetMapping("/detail")
    public RestResponse<AuthUserGroupDetailDTO> detail(@RequestParam Long groupId) {
        return RestResponse.buildSuccess(innerAuthUserGroupService.detail(groupId));
    }

    /** 新建用户组 */
    @PostMapping("/insert")
    public RestResponse<Object> insert(@RequestBody AuthUserGroupForm form) {
        innerAuthUserGroupService.insert(form);
        return RestResponse.buildSuccess();
    }

    /** 修改用户组（成员与角色整体覆盖） */
    @PostMapping("/update")
    public RestResponse<Object> update(@RequestBody AuthUserGroupForm form) {
        innerAuthUserGroupService.update(form);
        return RestResponse.buildSuccess();
    }

    /** 删除用户组 */
    @PostMapping("/delete")
    public RestResponse<Object> delete(@RequestParam Long groupId) {
        innerAuthUserGroupService.delete(groupId);
        return RestResponse.buildSuccess();
    }

    /** 加/减成员 */
    @PostMapping("/assign-user")
    public RestResponse<Object> assignUser(@RequestBody AuthUserGroupAssignForm form) {
        innerAuthUserGroupService.assignUser(form);
        return RestResponse.buildSuccess();
    }

    /** 绑定角色（覆盖） */
    @PostMapping("/assign-role")
    public RestResponse<Object> assignRole(@RequestBody AuthUserGroupAssignForm form) {
        innerAuthUserGroupService.assignRole(form);
        return RestResponse.buildSuccess();
    }
}
