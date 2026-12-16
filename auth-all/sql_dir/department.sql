-- =====================================================================
-- 部门（RBAC 扩展）MySQL 建表脚本
-- 用法： mysql -uroot -p aiops_resource < department.sql
-- 脚本可重复执行（幂等）。
-- Oracle 版本见 doc/sql/oracle.aiops_resource.init.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- 部门表
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sys_department` (
  `dept_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '部门id',
  `work_space_id` bigint(20) NOT NULL COMMENT '工作空间id',
  `parent_id` bigint(20) NOT NULL DEFAULT '0' COMMENT '父部门id，0为根部门',
  `dept_name` varchar(100) NOT NULL COMMENT '部门名称',
  `dept_code` varchar(100) DEFAULT NULL COMMENT '部门编码',
  `remark` varchar(200) DEFAULT NULL COMMENT '备注',
  `sort_num` int(11) NOT NULL DEFAULT '0' COMMENT '序号',
  `isvalid` tinyint(1) NOT NULL DEFAULT '1' COMMENT '是否有效',
  `create_user` bigint(20) DEFAULT NULL COMMENT '创建者',
  `create_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `modify_user` bigint(20) DEFAULT NULL COMMENT '更新者',
  `modify_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`dept_id`),
  KEY `sys_department_space_id` (`work_space_id`),
  KEY `sys_department_parent_id` (`parent_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='部门表';

-- ---------------------------------------------------------------------
-- 用户部门关系表（人员绑定部门）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sys_user_department` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '主键',
  `user_id` bigint(20) NOT NULL COMMENT '用户id',
  `dept_id` bigint(20) NOT NULL COMMENT '部门id',
  `is_main` tinyint(1) NOT NULL DEFAULT '0' COMMENT '是否主部门',
  `create_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `sys_user_dept_user_dept_id` (`user_id`,`dept_id`),
  KEY `sys_user_dept_dept_id` (`dept_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户部门关系表';

-- ---------------------------------------------------------------------
-- 部门角色关系表（部门绑定角色，成员继承该角色权限）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sys_department_role` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '主键',
  `dept_id` bigint(20) NOT NULL COMMENT '部门id',
  `role_id` bigint(20) NOT NULL COMMENT '角色id',
  `work_space_id` bigint(20) DEFAULT NULL COMMENT '工作空间id',
  `create_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `sys_dept_role_dept_role_id` (`dept_id`,`role_id`),
  KEY `sys_dept_role_role_id` (`role_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='部门角色关系表';

-- ---------------------------------------------------------------------
-- 菜单：部门管理（挂在「空间」菜单下，与角色管理同级）
-- ---------------------------------------------------------------------
INSERT INTO `sys_menu` (`menu_id`, `menu_name`, `parent_id`, `module_type`, `menu_path`, `isgroup`, `ismenu`, `isoutlink`, `icon`, `sort_num`, `isdefault`, `isvalid`, `create_user`, `modify_user`, `menu_no`)
SELECT 8, '部门管理', 2, 'RESOURCE_CONTROL', '/usermanage/space/department', 0, 1, 0, 'icon-bumen', 0, 0, 1, 1, 1, 'bumenguanli'
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu` WHERE `menu_no` = 'bumenguanli');

-- 绑定给默认的空间管理员角色（role_id = 2）
INSERT INTO `sys_role_menu` (`role_id`, `menu_id`, `create_time`)
SELECT 2, m.`menu_id`, NOW() FROM `sys_menu` m
WHERE m.`menu_no` = 'bumenguanli'
  AND NOT EXISTS (SELECT 1 FROM `sys_role_menu` rm WHERE rm.`role_id` = 2 AND rm.`menu_id` = m.`menu_id`);

-- 绑定给所有已拥有「用户管理」菜单的角色（超管 role_id=1 走全量放行，不需要）
INSERT INTO `sys_role_menu` (`role_id`, `menu_id`, `create_time`)
SELECT rm.`role_id`, m.`menu_id`, NOW()
FROM `sys_role_menu` rm
JOIN `sys_menu` m ON m.`menu_no` = 'bumenguanli'
WHERE rm.`menu_id` = 4
  AND rm.`role_id` <> 1
  AND NOT EXISTS (SELECT 1 FROM `sys_role_menu` x WHERE x.`role_id` = rm.`role_id` AND x.`menu_id` = m.`menu_id`);

-- 部门管理菜单的接口权限点（菜单id=8）
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/insert', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/insert' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/update', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/update' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/delete', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/delete' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/page', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/page' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'GET', '/auth/sys/department/detail', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/detail' AND `method` = 'GET');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'GET', '/auth/sys/department/tree', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/tree' AND `method` = 'GET');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/bindUser', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/bindUser' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/listUser', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/listUser' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'POST', '/auth/sys/department/bindRole', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/bindRole' AND `method` = 'POST');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'GET', '/auth/sys/department/listRole', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/listRole' AND `method` = 'GET');
INSERT INTO `sys_menu_resource` (`menu_id`, `method`, `path`, `create_time`)
SELECT 8, 'GET', '/auth/sys/department/listByUser', NOW() FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `sys_menu_resource` WHERE `path` = '/auth/sys/department/listByUser' AND `method` = 'GET');
