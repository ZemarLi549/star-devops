package com.iflytek.itsc.auth.resource.manager.service.inner.Impl;

import cn.hutool.core.collection.CollectionUtil;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.iflytek.itsc.auth.resource.manager.common.constants.Constant;
import com.iflytek.itsc.auth.resource.manager.common.exception.AuthBizException;
import com.iflytek.itsc.auth.resource.manager.common.utils.DozerBeanUtil;
import com.iflytek.itsc.auth.resource.manager.common.utils.UserCacheDeleteUtil;
import com.iflytek.itsc.auth.resource.manager.domain.builder.SysDepartmentBuilder;
import com.iflytek.itsc.auth.resource.manager.domain.dto.DepartmentTreeDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.RoleDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.SysDepartmentDTO;
import com.iflytek.itsc.auth.resource.manager.domain.dto.UserDTO;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserEntity;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentRoleBindForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentSaveForm;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentUserBindForm;
import com.iflytek.itsc.auth.resource.manager.domain.vo.BasePageParam;
import com.iflytek.itsc.auth.resource.manager.domain.vo.SysDepartmentPageParam;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserService;
import com.iflytek.itsc.auth.resource.manager.service.inner.InnerSysDepartmentService;
import org.apache.commons.lang3.StringUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import lombok.extern.slf4j.Slf4j;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.CollectionUtils;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * 部门管理：部门维护、人员绑定、角色绑定
 */
@Service
@Slf4j
public class InnerSysDepartmentServiceImpl implements InnerSysDepartmentService {

    @Autowired
    private SysDepartmentService sysDepartmentService;
    @Autowired
    private SysUserDepartmentService sysUserDepartmentService;
    @Autowired
    private SysDepartmentRoleService sysDepartmentRoleService;
    @Autowired
    private SysUserService sysUserService;
    @Autowired
    private SysRoleService sysRoleService;
    @Autowired
    private UserCacheDeleteUtil userCacheDeleteUtil;

    @Override
    public void insert(SysDepartmentSaveForm form) {
        Long parentId = null == form.getParentId() ? Constant.DEFAULT_PARENT_ID : form.getParentId();
        // 同级同名校验
        long count = sysDepartmentService.countByName(form.getWorkSpaceId(), parentId, form.getDeptName(), null);
        if (count > 0) {
            throw new AuthBizException("同一上级下存在同名部门！");
        }
        SysDepartmentEntity entity = SysDepartmentBuilder.buildInsertEntity(form);
        sysDepartmentService.save(entity);
    }

    @Override
    public void update(SysDepartmentSaveForm form) {
        SysDepartmentEntity exist = sysDepartmentService.getById(form.getDeptId());
        if (exist == null) {
            throw new AuthBizException("部门不存在！");
        }
        Long parentId = null == form.getParentId() ? Constant.DEFAULT_PARENT_ID : form.getParentId();
        // 不能挂到自己或自己的下级下面，避免成环
        if (form.getDeptId().equals(parentId)) {
            throw new AuthBizException("上级部门不能是自身！");
        }
        if (isDescendant(exist.getDeptId(), parentId)) {
            throw new AuthBizException("上级部门不能是自己的下级！");
        }
        long count = sysDepartmentService.countByName(exist.getWorkSpaceId(), parentId, form.getDeptName(), form.getDeptId());
        if (count > 0) {
            throw new AuthBizException("同一上级下存在同名部门！");
        }
        SysDepartmentEntity entity = SysDepartmentBuilder.buildUpdateEntity(form);
        sysDepartmentService.updateById(entity);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void delete(SysDepartmentSaveForm form) {
        SysDepartmentEntity exist = sysDepartmentService.getById(form.getDeptId());
        if (exist == null) {
            throw new AuthBizException("部门不存在！");
        }
        // 收集部门及其所有下级
        Set<Long> deptIds = new LinkedHashSet<>();
        deptIds.add(exist.getDeptId());
        collectChildren(exist.getDeptId(), deptIds);

        // 记录受影响用户，删除后清理权限缓存
        List<Long> affectedUserIds = sysUserDepartmentService.listUserIdsByDeptIds(deptIds);

        sysUserDepartmentService.deleteByDeptIds(deptIds);
        sysDepartmentRoleService.deleteByDeptIds(deptIds);
        sysDepartmentService.deleteByIds(deptIds);

        evictCache(affectedUserIds);
    }

    @Override
    public Page<SysDepartmentDTO> page(SysDepartmentPageParam param) {
        LambdaQueryWrapper<SysDepartmentEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysDepartmentEntity::getIsvalid, true);
        if (param.getWorkSpaceId() != null) {
            wrapper.eq(SysDepartmentEntity::getWorkSpaceId, param.getWorkSpaceId());
        }
        if (param.getParentId() != null) {
            wrapper.eq(SysDepartmentEntity::getParentId, param.getParentId());
        }
        if (StringUtils.isNotBlank(param.getDeptName())) {
            wrapper.like(SysDepartmentEntity::getDeptName, param.getDeptName());
        }
        wrapper.orderByAsc(SysDepartmentEntity::getSortNum).orderByAsc(SysDepartmentEntity::getDeptId);

        Page<SysDepartmentEntity> queryPage = sysDepartmentService.page(
                new Page<>(param.getPageNo(), param.getPageSize()), wrapper);
        Page<SysDepartmentDTO> page = DozerBeanUtil.convert(queryPage, SysDepartmentDTO.class);
        fillCount(page);
        return page;
    }

    @Override
    public SysDepartmentDTO detail(Long deptId) {
        SysDepartmentEntity entity = sysDepartmentService.getById(deptId);
        if (entity == null) {
            return null;
        }
        SysDepartmentDTO dto = DozerBeanUtil.convert(entity, SysDepartmentDTO.class);
        List<SysUserDepartmentEntity> userDepartments = sysUserDepartmentService.listByDeptId(deptId);
        dto.setUserIds(userDepartments.stream().map(SysUserDepartmentEntity::getUserId).collect(Collectors.toList()));
        List<SysDepartmentRoleEntity> deptRoles = sysDepartmentRoleService.listByDeptId(deptId);
        dto.setRoleIds(deptRoles.stream().map(SysDepartmentRoleEntity::getRoleId).collect(Collectors.toList()));
        dto.setUserCount(dto.getUserIds().size());
        dto.setRoleCount(dto.getRoleIds().size());
        if (entity.getParentId() != null) {
            SysDepartmentEntity parent = sysDepartmentService.getById(entity.getParentId());
            if (parent != null) {
                dto.setParentDeptName(parent.getDeptName());
            }
        }
        return dto;
    }

    @Override
    public List<DepartmentTreeDTO> tree(Long workSpaceId) {
        List<SysDepartmentEntity> list = sysDepartmentService.listValid(workSpaceId);
        List<DepartmentTreeDTO> tree = SysDepartmentBuilder.buildTree(list);
        // 补充人数与角色数
        Set<Long> deptIds = list.stream().map(SysDepartmentEntity::getDeptId).collect(Collectors.toSet());
        MapCounter userCounter = countUsers(deptIds);
        MapCounter roleCounter = countRoles(deptIds);
        for (DepartmentTreeDTO dto : tree) {
            fillTreeCount(dto, userCounter, roleCounter);
        }
        return tree;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void bindUser(SysDepartmentUserBindForm form) {
        SysDepartmentEntity dept = sysDepartmentService.getById(form.getDeptId());
        if (dept == null) {
            throw new AuthBizException("部门不存在！");
        }
        // 变更前的成员
        List<Long> oldUserIds = sysUserDepartmentService.listUserIdsByDeptId(form.getDeptId());
        Set<Long> newUserIds = new HashSet<>();
        if (!CollectionUtils.isEmpty(form.getUserIds())) {
            newUserIds.addAll(form.getUserIds());
        }

        // 全量重建绑定关系
        sysUserDepartmentService.deleteByDeptId(form.getDeptId());
        for (Long userId : newUserIds) {
            sysUserDepartmentService.insert(userId, form.getDeptId(), false);
        }

        // 清理新旧成员的权限缓存
        Set<Long> affected = new LinkedHashSet<>(oldUserIds);
        affected.addAll(newUserIds);
        evictCache(new ArrayList<>(affected));
    }

    @Override
    public Page<UserDTO> listUser(Long deptId, BasePageParam param) {
        List<Long> userIds = sysUserDepartmentService.listUserIdsByDeptId(deptId);
        if (userIds.isEmpty()) {
            return new Page<>(param.getPageNo(), param.getPageSize());
        }
        LambdaQueryWrapper<SysUserEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(SysUserEntity::getUserId, userIds)
                .eq(SysUserEntity::getIsvalid, true)
                .orderByAsc(SysUserEntity::getCreateTime);
        Page<SysUserEntity> queryPage = sysUserService.page(new Page<>(param.getPageNo(), param.getPageSize()), wrapper);
        return DozerBeanUtil.convert(queryPage, UserDTO.class);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void bindRole(SysDepartmentRoleBindForm form) {
        SysDepartmentEntity dept = sysDepartmentService.getById(form.getDeptId());
        if (dept == null) {
            throw new AuthBizException("部门不存在！");
        }
        // 变更前绑定该角色的部门成员
        List<Long> oldUserIds = sysUserDepartmentService.listUserIdsByDeptId(form.getDeptId());
        Set<Long> oldRoleIds = sysDepartmentRoleService.listByDeptId(form.getDeptId()).stream()
                .map(SysDepartmentRoleEntity::getRoleId)
                .collect(Collectors.toSet());

        Set<Long> newRoleIds = new HashSet<>();
        if (!CollectionUtils.isEmpty(form.getRoleIds())) {
            newRoleIds.addAll(form.getRoleIds());
        }

        // 全量重建绑定关系
        sysDepartmentRoleService.deleteByDeptId(form.getDeptId());
        for (Long roleId : newRoleIds) {
            sysDepartmentRoleService.insert(form.getDeptId(), roleId, dept.getWorkSpaceId());
        }

        // 角色变化会影响部门成员的权限缓存
        Set<Long> affected = new LinkedHashSet<>(oldUserIds);
        affected.addAll(sysUserDepartmentService.listUserIdsByDeptId(form.getDeptId()));
        evictCache(new ArrayList<>(affected));
    }

    @Override
    public List<RoleDTO> listRole(Long deptId) {
        List<SysDepartmentRoleEntity> deptRoles = sysDepartmentRoleService.listByDeptId(deptId);
        if (deptRoles.isEmpty()) {
            return new ArrayList<>();
        }
        List<Long> roleIds = deptRoles.stream().map(SysDepartmentRoleEntity::getRoleId).collect(Collectors.toList());
        return sysRoleService.listByIds(roleIds).stream()
                .map(role -> {
                    RoleDTO dto = new RoleDTO();
                    dto.setRoleId(role.getRoleId());
                    dto.setRoleName(role.getRoleName());
                    dto.setRemark(role.getRemark());
                    dto.setIsdefault(role.getIsdefault());
                    return dto;
                })
                .collect(Collectors.toList());
    }

    @Override
    public List<SysDepartmentDTO> listByUser(Long userId) {
        List<SysDepartmentEntity> list = sysDepartmentService.listByUserId(userId);
        return list.stream()
                .map(entity -> DozerBeanUtil.convert(entity, SysDepartmentDTO.class))
                .collect(Collectors.toList());
    }

    /**
     * 判断 candidate 是否是 deptId 的下级（含自身）
     */
    private boolean isDescendant(Long deptId, Long candidate) {
        if (candidate == null) {
            return false;
        }
        Set<Long> visited = new HashSet<>();
        List<Long> current = Collections.singletonList(candidate);
        while (!current.isEmpty()) {
            List<SysDepartmentEntity> entities = sysDepartmentService.listByIds(current);
            if (entities.isEmpty()) {
                return false;
            }
            List<Long> parents = new ArrayList<>();
            for (SysDepartmentEntity entity : entities) {
                if (deptId.equals(entity.getDeptId())) {
                    return true;
                }
                if (entity.getParentId() != null && visited.add(entity.getParentId())) {
                    parents.add(entity.getParentId());
                }
            }
            current = parents;
        }
        return false;
    }

    private void collectChildren(Long deptId, Set<Long> allDeptIds) {
        for (SysDepartmentEntity child : sysDepartmentService.listChildren(deptId)) {
            if (allDeptIds.add(child.getDeptId())) {
                collectChildren(child.getDeptId(), allDeptIds);
            }
        }
    }

    private void fillCount(Page<SysDepartmentDTO> page) {
        if (CollectionUtils.isEmpty(page.getRecords())) {
            return;
        }
        Set<Long> deptIds = page.getRecords().stream().map(SysDepartmentDTO::getDeptId).collect(Collectors.toSet());
        MapCounter userCounter = countUsers(deptIds);
        MapCounter roleCounter = countRoles(deptIds);
        for (SysDepartmentDTO dto : page.getRecords()) {
            dto.setUserCount(userCounter.get(dto.getDeptId()));
            dto.setRoleCount(roleCounter.get(dto.getDeptId()));
        }
    }

    private void fillTreeCount(DepartmentTreeDTO dto, MapCounter userCounter, MapCounter roleCounter) {
        dto.setUserCount(userCounter.get(dto.getDeptId()));
        dto.setRoleCount(roleCounter.get(dto.getDeptId()));
        if (!CollectionUtils.isEmpty(dto.getChild())) {
            for (DepartmentTreeDTO child : dto.getChild()) {
                fillTreeCount(child, userCounter, roleCounter);
            }
        }
    }

    private MapCounter countUsers(Set<Long> deptIds) {
        MapCounter counter = new MapCounter();
        if (deptIds.isEmpty()) {
            return counter;
        }
        for (SysUserDepartmentEntity entity : sysUserDepartmentService.listByDeptIds(deptIds)) {
            counter.add(entity.getDeptId());
        }
        return counter;
    }

    private MapCounter countRoles(Set<Long> deptIds) {
        MapCounter counter = new MapCounter();
        if (deptIds.isEmpty()) {
            return counter;
        }
        for (SysDepartmentRoleEntity entity : sysDepartmentRoleService.listByDeptIds(deptIds)) {
            counter.add(entity.getDeptId());
        }
        return counter;
    }

    /**
     * 清理受影响用户的权限缓存
     */
    private void evictCache(List<Long> userIds) {
        if (CollectionUtils.isEmpty(userIds)) {
            return;
        }
        List<String> accounts = sysUserService.listAccountByUserIds(userIds);
        if (!CollectionUtil.isEmpty(accounts)) {
            userCacheDeleteUtil.deleteUserCache(accounts);
        }
    }

    /**
     * 轻量计数器
     */
    private static class MapCounter {
        private final java.util.Map<Long, Integer> data = new java.util.HashMap<>();

        void add(Long key) {
            data.merge(key, 1, Integer::sum);
        }

        Integer get(Long key) {
            return data.getOrDefault(key, 0);
        }
    }
}
