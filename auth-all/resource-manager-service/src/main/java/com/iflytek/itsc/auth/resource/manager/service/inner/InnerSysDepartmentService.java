package com.iflytek.itsc.auth.resource.manager.service.inner;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.iflytek.itsc.auth.resource.manager.domain.dto.DepartmentTreeDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.RoleDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.SysDepartmentDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.UserDTO;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentRoleBindForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentSaveForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentUserBindForm;
import com.iflytek.itsc.auth.resource.manager.domain.vo.BasePageParam;
import com.iflytek.itsc.auth.resource.manager.domain.vo.SysDepartmentPageParam;

import java.util.List;

public interface InnerSysDepartmentService {

    /**
     * 新增部门
     */
    void insert(SysDepartmentSaveForm form);

    /**
     * 更新部门
     */
    void update(SysDepartmentSaveForm form);

    /**
     * 删除部门（含下级部门、人员绑定、角色绑定）
     */
    void delete(SysDepartmentSaveForm form);

    /**
     * 部门分页列表
     */
    Page<SysDepartmentDTO> page(SysDepartmentPageParam param);

    /**
     * 部门详情
     */
    SysDepartmentDTO detail(Long deptId);

    /**
     * 部门树
     */
    List<DepartmentTreeDTO> tree(Long workSpaceId);

    /**
     * 绑定人员到部门
     */
    void bindUser(SysDepartmentUserBindForm form);

    /**
     * 部门下的成员列表
     */
    Page<UserDTO> listUser(Long deptId, BasePageParam param);

    /**
     * 绑定角色到部门，部门成员继承该角色权限
     */
    void bindRole(SysDepartmentRoleBindForm form);

    /**
     * 部门绑定的角色列表
     */
    List<RoleDTO> listRole(Long deptId);

    /**
     * 用户所属部门列表
     */
    List<SysDepartmentDTO> listByUser(Long userId);
}
