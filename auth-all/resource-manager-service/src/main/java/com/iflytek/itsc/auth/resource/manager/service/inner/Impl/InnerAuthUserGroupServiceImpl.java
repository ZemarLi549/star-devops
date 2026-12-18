package com.iflytek.itsc.auth.resource.manager.service.inner.Impl;

import cn.hutool.core.collection.CollectionUtil;
import cn.hutool.core.util.StrUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.iflytek.itsc.auth.common.util.UserInfoContext;
import com.iflytek.itsc.auth.resource.manager.common.exception.AuthBizException;
import com.iflytek.itsc.auth.resource.manager.domain.dto.AuthUserGroupDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.AuthUserGroupDetailDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.EffectiveRoleDTO;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupMemberEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.form.AuthUserGroupAssignForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.AuthUserGroupForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.CopyPermissionForm;
import com.iflytek.itsc.auth.resource.manager.domain.vo.AuthUserGroupQueryParam;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupMemberService;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserService;
import com.iflytek.itsc.auth.resource.manager.service.inner.InnerAuthUserGroupService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 用户组服务实现。
 *
 * 权限来源有三条，按优先级：
 *   ① 用户组（GROUP）    —— 组上绑角色，成员入组即得
 *   ② 部门继承（DEPARTMENT）—— 部门绑角色，子部门继承父部门
 *   ③ 直接绑定（DIRECT） —— 用户直接绑角色
 * 三者取**并集**（同���权限点去重）；列表里标注来源，方便管理员看懂
 * 「这个人为什么有/没有某个权限」。
 */
@Service
public class InnerAuthUserGroupServiceImpl implements InnerAuthUserGroupService {

    @Autowired
    private AuthUserGroupService authUserGroupService;
    @Autowired
    private AuthUserGroupMemberService authUserGroupMemberService;
    @Autowired
    private AuthUserGroupRoleService authUserGroupRoleService;
    @Autowired
    private SysUserService sysUserService;
    @Autowired
    private SysRoleService sysRoleService;
    @Autowired
    private SysUserRoleService sysUserRoleService;
    @Autowired
    private SysUserDepartmentService sysUserDepartmentService;
    @Autowired
    private SysDepartmentService sysDepartmentService;
    @Autowired
    private SysDepartmentRoleService sysDepartmentRoleService;

    /** 默认工作空间（暂时只用内置空间） */
    private static final Long DEFAULT_WORK_SPACE_ID = 1L;

    @Override
    public Page<AuthUserGroupDTO> page(AuthUserGroupQueryParam param) {
        LambdaQueryWrapper<AuthUserGroupEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.like(StrUtil.isNotBlank(param.getGroupName()),
                AuthUserGroupEntity::getGroupName, param.getGroupName());
        wrapper.like(StrUtil.isNotBlank(param.getGroupCode()),
                AuthUserGroupEntity::getGroupCode, param.getGroupCode());
        wrapper.eq(AuthUserGroupEntity::getIsvalid, true);
        wrapper.orderByDesc(AuthUserGroupEntity::getCreateTime);

        Page<AuthUserGroupEntity> entityPage = authUserGroupService.page(
                new Page<>(param.getPageNo(), param.getPageSize()), wrapper);

        Page<AuthUserGroupDTO> result = new Page<>(param.getPageNo(), param.getPageSize());
        result.setTotal(entityPage.getTotal());
        result.setRecords(entityPage.getRecords().stream().map(this::toDTO).collect(Collectors.toList()));
        return result;
    }

    private AuthUserGroupDTO toDTO(AuthUserGroupEntity entity) {
        AuthUserGroupDTO dto = new AuthUserGroupDTO();
        dto.setGroupId(entity.getGroupId());
        dto.setGroupCode(entity.getGroupCode());
        dto.setGroupName(entity.getGroupName());
        dto.setRemark(entity.getRemark());
        dto.setIsvalid(entity.getIsvalid());
        dto.setCreateTime(entity.getCreateTime());
        dto.setModifyTime(entity.getModifyTime());

        List<AuthUserGroupMemberEntity> members = authUserGroupMemberService.listByGroupId(entity.getGroupId());
        dto.setUserCount((long) members.size());

        List<AuthUserGroupRoleEntity> groupRoles = authUserGroupRoleService.listByGroupId(entity.getGroupId());
        if (CollectionUtil.isNotEmpty(groupRoles)) {
            Map<Long, String> roleNames = roleNameMap(groupRoles.stream()
                    .map(AuthUserGroupRoleEntity::getRoleId).collect(Collectors.toList()));
            dto.setRoleNames(groupRoles.stream()
                    .map(AuthUserGroupRoleEntity::getRoleId)
                    .map(roleNames::get).filter(StrUtil::isNotBlank).distinct().collect(Collectors.toList()));
        } else {
            dto.setRoleNames(new ArrayList<>());
        }
        return dto;
    }

    @Override
    public AuthUserGroupDetailDTO detail(Long groupId) {
        AuthUserGroupEntity entity = authUserGroupService.getById(groupId);
        if (entity == null) {
            throw new AuthBizException("用户组不存在");
        }
        AuthUserGroupDetailDTO dto = new AuthUserGroupDetailDTO();
        dto.setGroupId(entity.getGroupId());
        dto.setGroupCode(entity.getGroupCode());
        dto.setGroupName(entity.getGroupName());
        dto.setRemark(entity.getRemark());
        dto.setIsvalid(entity.getIsvalid());
        dto.setCreateTime(entity.getCreateTime());
        dto.setModifyTime(entity.getModifyTime());

        List<AuthUserGroupMemberEntity> members = authUserGroupMemberService.listByGroupId(groupId);
        List<Long> userIds = members.stream().map(AuthUserGroupMemberEntity::getUserId)
                .distinct().collect(Collectors.toList());
        dto.setUserIds(userIds);
        if (CollectionUtil.isNotEmpty(userIds)) {
            Map<Long, String> userNames = sysUserService.listValid().stream()
                    .filter(u -> userIds.contains(u.getUserId()))
                    .collect(Collectors.toMap(SysUserEntity::getUserId,
                            u -> StrUtil.blankToDefault(u.getAccount(), String.valueOf(u.getUserId()))));
            dto.setUserNames(userIds.stream().map(userNames::get).filter(java.util.Objects::nonNull)
                    .collect(Collectors.toList()));
        } else {
            dto.setUserNames(new ArrayList<>());
        }

        List<AuthUserGroupRoleEntity> groupRoles = authUserGroupRoleService.listByGroupId(groupId);
        List<Long> roleIds = groupRoles.stream().map(AuthUserGroupRoleEntity::getRoleId)
                .distinct().collect(Collectors.toList());
        dto.setRoleIds(roleIds);
        if (CollectionUtil.isNotEmpty(roleIds)) {
            Map<Long, String> roleNames = roleNameMap(roleIds);
            dto.setRoleNames(roleIds.stream().map(roleNames::get).filter(StrUtil::isNotBlank)
                    .collect(Collectors.toList()));
        } else {
            dto.setRoleNames(new ArrayList<>());
        }
        return dto;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void insert(AuthUserGroupForm form) {
        if (StrUtil.isBlank(form.getGroupName())) {
            throw new AuthBizException("用户组名称不能为空");
        }
        if (StrUtil.isBlank(form.getGroupCode())) {
            form.setGroupCode(form.getGroupName());
        }
        if (authUserGroupService.existsByCode(form.getGroupCode(), null)) {
            throw new AuthBizException("用户组编码已存在");
        }
        AuthUserGroupEntity entity = new AuthUserGroupEntity();
        entity.setGroupCode(form.getGroupCode());
        entity.setGroupName(form.getGroupName());
        entity.setRemark(form.getRemark());
        entity.setWorkSpaceId(form.getWorkSpaceId() == null ? DEFAULT_WORK_SPACE_ID : form.getWorkSpaceId());
        entity.setIsvalid(true);
        entity.setCreateUser(UserInfoContext.getUserId());
        authUserGroupService.save(entity);

        replaceRoles(entity.getGroupId(), form.getRoleIds());
        replaceMembers(entity.getGroupId(), form.getUserIds());
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void update(AuthUserGroupForm form) {
        AuthUserGroupEntity entity = authUserGroupService.getById(form.getGroupId());
        if (entity == null) {
            throw new AuthBizException("用户组不存在");
        }
        if (StrUtil.isNotBlank(form.getGroupName())) {
            entity.setGroupName(form.getGroupName());
        }
        entity.setRemark(form.getRemark());
        entity.setModifyUser(UserInfoContext.getUserId());
        authUserGroupService.updateById(entity);

        if (form.getRoleIds() != null) {
            replaceRoles(entity.getGroupId(), form.getRoleIds());
        }
        if (form.getUserIds() != null) {
            replaceMembers(entity.getGroupId(), form.getUserIds());
        }
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void delete(Long groupId) {
        AuthUserGroupEntity entity = authUserGroupService.getById(groupId);
        if (entity == null) {
            throw new AuthBizException("用户组不存在");
        }
        authUserGroupMemberService.deleteByGroupId(groupId);
        authUserGroupRoleService.deleteByGroupId(groupId);
        authUserGroupService.removeById(groupId);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void assignUser(AuthUserGroupAssignForm form) {
        if (authUserGroupService.getById(form.getGroupId()) == null) {
            throw new AuthBizException("用户组不存在");
        }
        if (CollectionUtil.isEmpty(form.getUserIds())) {
            return;
        }
        if (Boolean.TRUE.equals(form.getAdd())) {
            Set<Long> exists = authUserGroupMemberService.listByGroupId(form.getGroupId()).stream()
                    .map(AuthUserGroupMemberEntity::getUserId).collect(Collectors.toSet());
            for (Long userId : form.getUserIds()) {
                if (!exists.contains(userId)) {
                    AuthUserGroupMemberEntity member = new AuthUserGroupMemberEntity();
                    member.setUserId(userId);
                    member.setGroupId(form.getGroupId());
                    member.setCreateUser(UserInfoContext.getUserId());
                    authUserGroupMemberService.save(member);
                }
            }
        } else {
            authUserGroupMemberService.deleteByGroupIdAndUserIds(form.getGroupId(), form.getUserIds());
        }
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void assignRole(AuthUserGroupAssignForm form) {
        if (authUserGroupService.getById(form.getGroupId()) == null) {
            throw new AuthBizException("用户组不存在");
        }
        replaceRoles(form.getGroupId(), form.getRoleIds());
    }

    private void replaceRoles(Long groupId, List<Long> roleIds) {
        authUserGroupRoleService.deleteByGroupId(groupId);
        if (CollectionUtil.isEmpty(roleIds)) {
            return;
        }
        for (Long roleId : new LinkedHashSet<>(roleIds)) {
            AuthUserGroupRoleEntity entity = new AuthUserGroupRoleEntity();
            entity.setGroupId(groupId);
            entity.setRoleId(roleId);
            entity.setCreateUser(UserInfoContext.getUserId());
            authUserGroupRoleService.save(entity);
        }
    }

    private void replaceMembers(Long groupId, List<Long> userIds) {
        authUserGroupMemberService.deleteByGroupId(groupId);
        if (CollectionUtil.isEmpty(userIds)) {
            return;
        }
        for (Long userId : new LinkedHashSet<>(userIds)) {
            AuthUserGroupMemberEntity entity = new AuthUserGroupMemberEntity();
            entity.setUserId(userId);
            entity.setGroupId(groupId);
            entity.setCreateUser(UserInfoContext.getUserId());
            authUserGroupMemberService.save(entity);
        }
    }

    // ------------------------------------------------------------------ 有效角色

    @Override
    public List<EffectiveRoleDTO> listEffectiveRoles(Long userId) {
        if (userId == null) {
            return new ArrayList<>();
        }
        List<EffectiveRoleDTO> result = new ArrayList<>();
        Set<String> seen = new HashSet<>();

        // ① 用户组（优先级 1）
        List<Long> groupIds = authUserGroupMemberService.listGroupIdsByUserId(userId);
        if (CollectionUtil.isNotEmpty(groupIds)) {
            Map<Long, String> groupNameMap = authUserGroupService.listGroupsByIds(groupIds).stream()
                    .collect(Collectors.toMap(AuthUserGroupEntity::getGroupId,
                            AuthUserGroupEntity::getGroupName, (a, b) -> a));
            Map<Long, List<Long>> groupRoleMap = authUserGroupRoleService.listGroupRoleMap(groupIds);
            Map<Long, String> roleNames = roleNameMap(allRoleIds(groupRoleMap));
            for (Map.Entry<Long, List<Long>> entry : groupRoleMap.entrySet()) {
                for (Long roleId : entry.getValue()) {
                    String key = "GROUP:" + roleId + ":" + entry.getKey();
                    if (seen.add(key)) {
                        result.add(build(roleId, roleNames.get(roleId), "GROUP",
                                groupNameMap.get(entry.getKey())));
                    }
                }
            }
        }

        // ② 部门继承（含子部门）（优先级 2）
        List<SysUserDepartmentEntity> userDepts = sysUserDepartmentService.listByUserId(userId);
        if (CollectionUtil.isNotEmpty(userDepts)) {
            List<Long> deptIds = new ArrayList<>();
            for (SysUserDepartmentEntity ud : userDepts) {
                deptIds.add(ud.getDeptId());
                deptIds.addAll(descendantDeptIds(ud.getDeptId()));
            }
            List<SysDepartmentRoleEntity> deptRoles = sysDepartmentRoleService.listByDeptIds(
                    new LinkedHashSet<>(deptIds));
            Map<Long, String> deptNameMap = sysDepartmentService.listAllValid().stream()
                    .collect(Collectors.toMap(SysDepartmentEntity::getDeptId,
                            SysDepartmentEntity::getDeptName, (a, b) -> a));
            Map<Long, String> roleNames = roleNameMap(deptRoles.stream()
                    .map(SysDepartmentRoleEntity::getRoleId).distinct().collect(Collectors.toList()));
            for (SysDepartmentRoleEntity dr : deptRoles) {
                String key = "DEPARTMENT:" + dr.getRoleId() + ":" + dr.getDeptId();
                if (seen.add(key)) {
                    result.add(build(dr.getRoleId(), roleNames.get(dr.getRoleId()), "DEPARTMENT",
                            deptNameMap.get(dr.getDeptId())));
                }
            }
        }

        // ③ 直接绑定（优先级 3）
        List<SysUserRoleEntity> directRoles = sysUserRoleService.listByUserId(userId);
        if (CollectionUtil.isNotEmpty(directRoles)) {
            Map<Long, String> roleNames = roleNameMap(directRoles.stream()
                    .map(SysUserRoleEntity::getRoleId).distinct().collect(Collectors.toList()));
            for (SysUserRoleEntity ur : directRoles) {
                String key = "DIRECT:" + ur.getRoleId();
                if (seen.add(key)) {
                    result.add(build(ur.getRoleId(), roleNames.get(ur.getRoleId()), "DIRECT", null));
                }
            }
        }
        return result;
    }

    private EffectiveRoleDTO build(Long roleId, String roleName, String source, String sourceName) {
        EffectiveRoleDTO dto = new EffectiveRoleDTO();
        dto.setRoleId(roleId);
        dto.setRoleName(roleName);
        dto.setSource(source);
        dto.setSourceName(sourceName);
        return dto;
    }

    /** 部门及其所有子孙部门id */
    private List<Long> descendantDeptIds(Long deptId) {
        List<Long> out = new ArrayList<>();
        List<SysDepartmentEntity> children = sysDepartmentService.listChildren(deptId);
        for (SysDepartmentEntity child : children) {
            out.add(child.getDeptId());
            out.addAll(descendantDeptIds(child.getDeptId()));
        }
        return out;
    }

    private List<Long> allRoleIds(Map<Long, List<Long>> map) {
        List<Long> out = new ArrayList<>();
        map.values().forEach(out::addAll);
        return out.stream().distinct().collect(Collectors.toList());
    }

    private Map<Long, String> roleNameMap(List<Long> roleIds) {
        if (CollectionUtil.isEmpty(roleIds)) {
            return Collections.emptyMap();
        }
        Map<Long, String> map = new HashMap<>();
        for (SysRoleEntity role : sysRoleService.listValid()) {
            if (roleIds.contains(role.getRoleId())) {
                map.put(role.getRoleId(), role.getRoleName());
            }
        }
        return map;
    }

    // ------------------------------------------------------------------ 一键复制权限

    @Override
    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> copyPermission(CopyPermissionForm form) {
        Long sourceUserId = form.getSourceUserId();
        if (sourceUserId == null) {
            throw new AuthBizException("请选择权限来源用户");
        }
        if (CollectionUtil.isEmpty(form.getTargetUserIds())) {
            throw new AuthBizException("请选择目标用户");
        }
        // 超管的权限不能被复制出去（防止把管理员一键发给全公司）
        if (sysUserService.isSuperAdmin(sourceUserId)) {
            throw new AuthBizException("超管权限不可复制");
        }
        List<String> scope = CollectionUtil.isEmpty(form.getCopyScope())
                ? java.util.Arrays.asList("group", "department", "role")
                : form.getCopyScope();
        boolean overwrite = !Boolean.FALSE.equals(form.getOverwrite());

        int copied = 0;
        int skipped = 0;

        // ① 用户组
        if (scope.contains("group")) {
            List<Long> groupIds = authUserGroupMemberService.listGroupIdsByUserId(sourceUserId);
            for (Long targetUserId : form.getTargetUserIds()) {
                if (targetUserId.equals(sourceUserId)) {
                    skipped++;
                    continue;
                }
                if (overwrite) {
                    // 只清掉「同样的组」，不动目标用户自己的其它组
                    List<Long> targetGroupIds = authUserGroupMemberService.listGroupIdsByUserId(targetUserId);
                    List<Long> toRemove = targetGroupIds.stream().filter(groupIds::contains)
                            .collect(Collectors.toList());
                    if (CollectionUtil.isNotEmpty(toRemove)) {
                        authUserGroupMemberService.deleteByGroupIdsAndUserIds(groupIds, toRemove);
                    }
                }
                for (Long groupId : groupIds) {
                    boolean exists = authUserGroupMemberService.listGroupIdsByUserId(targetUserId).contains(groupId);
                    if (!exists) {
                        AuthUserGroupMemberEntity member = new AuthUserGroupMemberEntity();
                        member.setUserId(targetUserId);
                        member.setGroupId(groupId);
                        member.setCreateUser(UserInfoContext.getUserId());
                        authUserGroupMemberService.save(member);
                    }
                }
            }
            copied++;
        }

        // ② 部门
        if (scope.contains("department")) {
            List<SysUserDepartmentEntity> sourceDepts = sysUserDepartmentService.listByUserId(sourceUserId);
            for (Long targetUserId : form.getTargetUserIds()) {
                if (targetUserId.equals(sourceUserId)) {
                    continue;
                }
                if (overwrite) {
                    sysUserDepartmentService.deleteByUserId(targetUserId);
                }
                for (SysUserDepartmentEntity sd : sourceDepts) {
                    sysUserDepartmentService.insert(targetUserId, sd.getDeptId(), sd.getIsMain());
                }
            }
            copied++;
        }

        // ③ 直绑角色
        if (scope.contains("role")) {
            List<SysUserRoleEntity> sourceRoles = sysUserRoleService.listByUserId(sourceUserId);
            for (Long targetUserId : form.getTargetUserIds()) {
                if (targetUserId.equals(sourceUserId)) {
                    continue;
                }
                if (overwrite) {
                    sysUserRoleService.deleteByUserIds(java.util.Collections.singletonList(targetUserId));
                }
                for (SysUserRoleEntity sr : sourceRoles) {
                    sysUserRoleService.insert(targetUserId, sr.getRoleId(), sr.getWorkSpaceId());
                }
            }
            copied++;
        }

        Map<String, Object> result = new HashMap<>();
        result.put("copied", copied);
        result.put("skipped", skipped);
        return result;
    }
}
