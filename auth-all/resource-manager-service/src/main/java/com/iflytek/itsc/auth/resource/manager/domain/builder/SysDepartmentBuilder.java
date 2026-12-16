package com.iflytek.itsc.auth.resource.manager.domain.builder;

import com.iflytek.itsc.auth.common.util.UserInfoContext;
import com.iflytek.itsc.auth.resource.manager.common.constants.Constant;
import com.iflytek.itsc.auth.resource.manager.domain.dto.DepartmentTreeDTO;
import com.iflytek.itsc.auth.resource.manager.domain.entity.SysDepartmentEntity;
import com.iflytek.itsc.auth.resource.manager.domain.form.SysDepartmentSaveForm;

import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * 部门对象装配
 */
public class SysDepartmentBuilder {

    public static SysDepartmentEntity buildInsertEntity(SysDepartmentSaveForm form) {
        SysDepartmentEntity entity = new SysDepartmentEntity();
        entity.setWorkSpaceId(form.getWorkSpaceId());
        entity.setParentId(null == form.getParentId() ? Constant.DEFAULT_PARENT_ID : form.getParentId());
        entity.setDeptName(form.getDeptName());
        entity.setDeptCode(form.getDeptCode());
        entity.setRemark(form.getRemark());
        entity.setSortNum(null == form.getSortNum() ? 0 : form.getSortNum());
        entity.setIsvalid(true);
        entity.setCreateUser(UserInfoContext.getUserId());
        entity.setModifyUser(UserInfoContext.getUserId());
        entity.setCreateTime(new Date());
        entity.setModifyTime(new Date());
        return entity;
    }

    public static SysDepartmentEntity buildUpdateEntity(SysDepartmentSaveForm form) {
        SysDepartmentEntity entity = new SysDepartmentEntity();
        entity.setDeptId(form.getDeptId());
        entity.setParentId(null == form.getParentId() ? Constant.DEFAULT_PARENT_ID : form.getParentId());
        entity.setDeptName(form.getDeptName());
        entity.setDeptCode(form.getDeptCode());
        entity.setRemark(form.getRemark());
        entity.setSortNum(form.getSortNum());
        entity.setModifyUser(UserInfoContext.getUserId());
        entity.setModifyTime(new Date());
        return entity;
    }

    /**
     * 组装部门树
     */
    public static List<DepartmentTreeDTO> buildTree(List<SysDepartmentEntity> list) {
        Map<Long, DepartmentTreeDTO> id2NodeMap = new LinkedHashMap<>();
        for (SysDepartmentEntity entity : list) {
            DepartmentTreeDTO dto = new DepartmentTreeDTO();
            dto.setDeptId(entity.getDeptId());
            dto.setWorkSpaceId(entity.getWorkSpaceId());
            dto.setParentId(entity.getParentId());
            dto.setDeptName(entity.getDeptName());
            dto.setDeptCode(entity.getDeptCode());
            dto.setRemark(entity.getRemark());
            dto.setSortNum(entity.getSortNum());
            dto.setIsvalid(entity.getIsvalid());
            dto.setChild(new ArrayList<>());
            id2NodeMap.put(entity.getDeptId(), dto);
        }

        // 将子集放入父级children中
        for (DepartmentTreeDTO node : id2NodeMap.values()) {
            DepartmentTreeDTO parentNode = id2NodeMap.get(node.getParentId());
            if (parentNode != null) {
                parentNode.getChild().add(node);
            }
        }

        // 只取一级节点
        return id2NodeMap.values().stream()
                .filter(s -> Constant.DEFAULT_PARENT_ID.equals(s.getParentId()))
                .collect(Collectors.toList());
    }
}
