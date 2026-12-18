package com.iflytek.itsc.auth.resource.manager.service.base.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.github.yulichang.base.MPJBaseServiceImpl;
import com.github.yulichang.wrapper.MPJLambdaWrapper;
import com.iflytek.itsc.auth.resource.manager.domain.entity.AuthUserGroupEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupMemberService;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.AuthUserGroupService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentRoleService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserDepartmentService;
import com.iflytek.itsc.auth.resource.manager.service.base.SysUserRoleService;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysRoleEntity;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysUserRoleEntity;
import com.iflytek.itsc.auth.resource.manager.mapper.SysUserRoleMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import lombok.extern.slf4j.Slf4j;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

@Service("sysUserRoleService")
@Slf4j
public class SysUserRoleServiceImpl extends MPJBaseServiceImpl<SysUserRoleMapper, SysUserRoleEntity> implements SysUserRoleService {

    @Autowired
    private SysDepartmentRoleService sysDepartmentRoleService;
    @Autowired
    private SysDepartmentService sysDepartmentService;
    @Autowired
    private SysUserDepartmentService sysUserDepartmentService;
    @Autowired
    private AuthUserGroupService authUserGroupService;
    @Autowired
    private AuthUserGroupMemberService authUserGroupMemberService;
    @Autowired
    private AuthUserGroupRoleService authUserGroupRoleService;

    @Override
    public void deleteByUserIds(Collection<Long> userIds) {
        LambdaQueryWrapper<SysUserRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.in(SysUserRoleEntity::getUserId, userIds);
        this.remove(wrapper);
    }

    @Override
    public void insert(Long userId, Long roleId, Long workSpaceId) {
        SysUserRoleEntity entity = new SysUserRoleEntity();
        entity.setUserId(userId);
        entity.setRoleId(roleId);
        entity.setWorkSpaceId(workSpaceId);
        this.save(entity);
    }

    @Override
    public List<Long> listRoleIdsBy(Long userId, Long workSpaceId) {
        List<SysUserRoleEntity> list = this.lambdaQuery()
                .eq(SysUserRoleEntity::getUserId, userId)
                .eq(SysUserRoleEntity::getWorkSpaceId, workSpaceId)
                .select(SysUserRoleEntity::getRoleId)
                .list();
        return list.stream().map(SysUserRoleEntity::getRoleId).collect(Collectors.toList());
    }

    @Override
    public List<SysUserRoleEntity> listByRoleId(Long roleId) {
        return this.lambdaQuery()
                .eq(SysUserRoleEntity::getRoleId, roleId)
                .list();
    }

    @Override
    public void deleteByWorkSpaceId(Long workSpaceId) {
        LambdaQueryWrapper<SysUserRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUserRoleEntity::getWorkSpaceId, workSpaceId);
        this.remove(wrapper);
    }

    @Override
    public void deleteBy(Long userId, Long workSpaceId) {
        LambdaQueryWrapper<SysUserRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUserRoleEntity::getWorkSpaceId, workSpaceId);
        wrapper.eq(SysUserRoleEntity::getUserId, userId);
        this.remove(wrapper);
    }

    @Override
    public void deleteByUserIdSpaceIds(Long userId, Collection<Long> spaceIds) {
        LambdaQueryWrapper<SysUserRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUserRoleEntity::getUserId, userId);
        wrapper.in(SysUserRoleEntity::getWorkSpaceId, spaceIds);
        this.remove(wrapper);
    }

    @Override
    public void deleteBySpaceIdUserIds(Long workSpaceId, Collection<Long> userIds) {
        LambdaQueryWrapper<SysUserRoleEntity> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(SysUserRoleEntity::getWorkSpaceId, workSpaceId);
        wrapper.in(SysUserRoleEntity::getUserId, userIds);
        this.remove(wrapper);
    }

    @Override
    public List<SysUserRoleEntity> listBy(Long workSpaceId, List<Long> roleIds) {
        return this.lambdaQuery()
                .eq(SysUserRoleEntity::getWorkSpaceId, workSpaceId)
                .in(SysUserRoleEntity::getRoleId, roleIds)
                .list();
    }

    @Override
    public Map<Long, String> listSpaceUserRoleName(Long userId) {
        MPJLambdaWrapper<SysUserRoleEntity> wrapper = new MPJLambdaWrapper<SysUserRoleEntity>()
                .select(SysUserRoleEntity::getWorkSpaceId)
                .select(SysRoleEntity::getRoleName)
                .leftJoin(SysRoleEntity.class, SysRoleEntity::getRoleId, SysUserRoleEntity::getRoleId)
                .eq(SysUserRoleEntity::getUserId, userId)
                .isNotNull(SysUserRoleEntity::getWorkSpaceId);
        List<SysUserRoleEntity> list = this.baseMapper.selectList(wrapper);

        return list.stream()
                .collect(Collectors.groupingBy(SysUserRoleEntity::getWorkSpaceId,
                        Collectors.mapping(SysUserRoleEntity::getRoleName, Collectors.joining(","))));
    }

    @Override
    public List<SysUserRoleEntity> listByUserIds(Collection<Long> userIds) {
        return this.lambdaQuery()
                .in(SysUserRoleEntity::getUserId, userIds)
                .list();
    }

    @Override
    public List<SysUserRoleEntity> listByUserId(Long userId) {
        return this.lambdaQuery()
                .eq(SysUserRoleEntity::getUserId, userId)
                .list();
    }

    @Override
    public Long getRoleIdByUserIdAndWorkspaceId(Long userId, Long workspaceId) {
        SysUserRoleEntity sysUserRoleEntity = this.lambdaQuery().
                select(SysUserRoleEntity::getRoleId)
                .eq(SysUserRoleEntity::getUserId, userId)
                .eq(SysUserRoleEntity::getWorkSpaceId, workspaceId).one();
        if (null != sysUserRoleEntity) {
           return sysUserRoleEntity.getRoleId();
        }
        return null;
    }

    @Override
    public Map<Long, List<Long>> listEffectiveRoleIdsBySpace(Long userId) {
        Map<Long, List<Long>> spaceToRoleIds = new LinkedHashMap<>();
        // 权限来源有三条，按优先级排列（取并集，同一角色只留一条）：
        //   ① 用户组 —— 组上绑角色，成员入组即得
        //   ② 部门继承 —— 部门绑角色，**子部门继承父部门**
        //   ③ 直接绑定 —— 用户直接绑角色
        // 先加高优先级的，列表里靠前的来源在展示时也更靠前。

        // ① 用户组
        List<Long> groupIds = authUserGroupMemberService.listGroupIdsByUserId(userId);
        if (!groupIds.isEmpty()) {
            Map<Long, List<Long>> groupRoleMap = authUserGroupRoleService.listGroupRoleMap(groupIds);
            Map<Long, Long> groupSpaceMap = new HashMap<>();
            for (AuthUserGroupEntity group : authUserGroupService.listGroupsByIds(groupIds)) {
                groupSpaceMap.put(group.getGroupId(),
                        group.getWorkSpaceId() == null ? 0L : group.getWorkSpaceId());
            }
            for (Map.Entry<Long, List<Long>> entry : groupRoleMap.entrySet()) {
                Long spaceId = groupSpaceMap.get(entry.getKey());
                for (Long roleId : entry.getValue()) {
                    addRoleId(spaceToRoleIds, spaceId, roleId);
                }
            }
        }

        // ② 部门继承（含子部门）
        for (SysDepartmentRoleEntity entity : listDeptRolesWithChildren(userId)) {
            addRoleId(spaceToRoleIds, entity.getWorkSpaceId(), entity.getRoleId());
        }

        // ③ 直接绑定
        List<SysUserRoleEntity> directList = this.listByUserId(userId);
        for (SysUserRoleEntity entity : directList) {
            addRoleId(spaceToRoleIds, entity.getWorkSpaceId(), entity.getRoleId());
        }
        return spaceToRoleIds;
    }

    /**
     * 用户所在部门（含所有子孙部门）绑定的角色。
     * 子部门继承父部门的角色 —— 与数据范围的「本部门及子部门」口径保持一致。
     */
    private List<SysDepartmentRoleEntity> listDeptRolesWithChildren(Long userId) {
        List<SysUserDepartmentEntity> userDepts = sysUserDepartmentService.listByUserId(userId);
        if (userDepts.isEmpty()) {
            return Collections.emptyList();
        }
        Set<Long> deptIds = new LinkedHashSet<>();
        for (SysUserDepartmentEntity ud : userDepts) {
            collectDeptAndChildren(ud.getDeptId(), deptIds);
        }
        return sysDepartmentRoleService.listByDeptIds(deptIds);
    }

    private void collectDeptAndChildren(Long deptId, Set<Long> collector) {
        if (deptId == null || !collector.add(deptId)) {
            return;
        }
        for (SysDepartmentEntity child : sysDepartmentService.listChildren(deptId)) {
            collectDeptAndChildren(child.getDeptId(), collector);
        }
    }

    @Override
    public List<Long> listEffectiveRoleIdsBySpace(Long userId, Long workSpaceId) {
        List<Long> roleIds = listEffectiveRoleIdsBySpace(userId).get(workSpaceId);
        return roleIds == null ? new ArrayList<>() : roleIds;
    }

    /**
     * 记录角色，兼容同一个空间下直接绑定与部门继承的重复角色
     */
    private void addRoleId(Map<Long, List<Long>> spaceToRoleIds, Long workSpaceId, Long roleId) {
        if (workSpaceId == null || roleId == null) {
            return;
        }
        List<Long> roleIds = spaceToRoleIds.computeIfAbsent(workSpaceId, k -> new ArrayList<>());
        if (!roleIds.contains(roleId)) {
            roleIds.add(roleId);
        }
    }
}