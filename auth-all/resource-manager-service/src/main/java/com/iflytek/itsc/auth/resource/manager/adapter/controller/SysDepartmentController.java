package com.iflytek.itsc.auth.resource.manager.adapter.controller;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.iflytek.itsc.auth.resource.manager.domain.dto.DepartmentTreeDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.RoleDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.SysDepartmentDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.UserDTO;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentRoleBindForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentSaveForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentUserBindForm;
import com.iflytek.itsc.auth.resource.manager.domain.validator.group.AddGroup;
import com.iflytek.itsc.auth.resource.manager.domain.validator.group.DeleteGroup;
import com.iflytek.itsc.auth.resource.manager.domain.validator.group.UpdateGroup;
import com.iflytek.itsc.auth.resource.manager.domain.vo.BasePageParam;
import com.iflytek.itsc.auth.resource.manager.domain.vo.SysDepartmentPageParam;
import com.iflytek.itsc.auth.resource.manager.domain.vo.SysDepartmentUserPageParam;
import com.iflytek.itsc.auth.resource.manager.service.inner.InnerSysDepartmentService;
import com.iflytek.itsc.web.response.RestResponse;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 部门管理
 */
@RestController
@RequestMapping("/sys/department")
public class SysDepartmentController {

    @Autowired
    private InnerSysDepartmentService innerSysDepartmentService;

    /**
     * 新增部门
     */
    @PostMapping("/insert")
    public RestResponse<Object> insert(@Validated(AddGroup.class) @RequestBody SysDepartmentSaveForm form) {
        innerSysDepartmentService.insert(form);
        return RestResponse.buildSuccess();
    }

    /**
     * 更新部门
     */
    @PostMapping("/update")
    public RestResponse<Object> update(@Validated(UpdateGroup.class) @RequestBody SysDepartmentSaveForm form) {
        innerSysDepartmentService.update(form);
        return RestResponse.buildSuccess();
    }

    /**
     * 删除部门
     */
    @PostMapping("/delete")
    public RestResponse<Object> delete(@Validated(DeleteGroup.class) @RequestBody SysDepartmentSaveForm form) {
        innerSysDepartmentService.delete(form);
        return RestResponse.buildSuccess();
    }

    /**
     * 部门分页列表
     */
    @PostMapping("/page")
    public RestResponse<Page<SysDepartmentDTO>> page(@RequestBody SysDepartmentPageParam param) {
        Page<SysDepartmentDTO> page = innerSysDepartmentService.page(param);
        return RestResponse.buildSuccess(page);
    }

    /**
     * 部门详情
     */
    @GetMapping("/detail")
    public RestResponse<SysDepartmentDTO> detail(@RequestParam("deptId") Long deptId) {
        return RestResponse.buildSuccess(innerSysDepartmentService.detail(deptId));
    }

    /**
     * 部门树
     */
    @GetMapping("/tree")
    public RestResponse<List<DepartmentTreeDTO>> tree(@RequestParam(value = "workSpaceId", required = false) Long workSpaceId) {
        return RestResponse.buildSuccess(innerSysDepartmentService.tree(workSpaceId));
    }

    /**
     * 绑定人员到部门
     */
    @PostMapping("/bindUser")
    public RestResponse<Object> bindUser(@RequestBody SysDepartmentUserBindForm form) {
        innerSysDepartmentService.bindUser(form);
        return RestResponse.buildSuccess();
    }

    /**
     * 部门下的成员列表
     */
    @PostMapping("/listUser")
    public RestResponse<Page<UserDTO>> listUser(@RequestBody SysDepartmentUserPageParam param) {
        return RestResponse.buildSuccess(innerSysDepartmentService.listUser(param.getDeptId(), param));
    }

    /**
     * 绑定角色到部门
     */
    @PostMapping("/bindRole")
    public RestResponse<Object> bindRole(@RequestBody SysDepartmentRoleBindForm form) {
        innerSysDepartmentService.bindRole(form);
        return RestResponse.buildSuccess();
    }

    /**
     * 部门绑定的角色列表
     */
    @GetMapping("/listRole")
    public RestResponse<List<RoleDTO>> listRole(@RequestParam("deptId") Long deptId) {
        return RestResponse.buildSuccess(innerSysDepartmentService.listRole(deptId));
    }

    /**
     * 用户所属部门列表
     */
    @GetMapping("/listByUser")
    public RestResponse<List<SysDepartmentDTO>> listByUser(@RequestParam("userId") Long userId) {
        return RestResponse.buildSuccess(innerSysDepartmentService.listByUser(userId));
    }
}
