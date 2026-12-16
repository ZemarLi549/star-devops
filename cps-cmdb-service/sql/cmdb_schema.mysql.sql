-- =====================================================================
-- CMDB 资源库（cmdb_* 表）建表脚本 —— MySQL
-- 由 scripts/gen_schema.py 生成，Oracle / MySQL 结构保持一致
-- =====================================================================

-- cmdb_ci_type（资源类型）
CREATE TABLE IF NOT EXISTS `cmdb_ci_type` (
  `ci_type_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '资源类型id',
  `type_code` varchar(64) NOT NULL COMMENT '类型编码',
  `type_name` varchar(100) NOT NULL COMMENT '类型名称',
  `parent_type_id` bigint(20) COMMENT '父类型id',
  `icon` varchar(100) COMMENT '图标',
  `sort_num` int(11) DEFAULT 0 NOT NULL COMMENT '序号',
  `isvalid` tinyint(1) DEFAULT 1 NOT NULL COMMENT '是否有效',
  PRIMARY KEY (`ci_type_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资源类型';

-- cmdb_dept（部门）
CREATE TABLE IF NOT EXISTS `cmdb_dept` (
  `dept_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '部门id',
  `platform_dept_id` bigint(20) COMMENT '平台部门id（aiops_resource.sys_department）',
  `dept_code` varchar(64) COMMENT '部门编码',
  `dept_name` varchar(100) NOT NULL COMMENT '部门名称',
  `parent_id` bigint(20) DEFAULT 0 NOT NULL COMMENT '父部门id',
  `dept_path` varchar(500) NOT NULL COMMENT '部门路径',
  `path_name` varchar(500) NOT NULL COMMENT '部门全路径名称',
  `sort_num` int(11) DEFAULT 0 NOT NULL COMMENT '序号',
  `isvalid` tinyint(1) DEFAULT 1 NOT NULL COMMENT '是否有效',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  `modify_time` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`dept_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='部门';

-- cmdb_ci（资源实例）
CREATE TABLE IF NOT EXISTS `cmdb_ci` (
  `ci_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '资源id',
  `ci_type_id` bigint(20) NOT NULL COMMENT '资源类型id',
  `ci_code` varchar(100) NOT NULL COMMENT '资源编码',
  `ci_name` varchar(200) NOT NULL COMMENT '资源名称',
  `status` varchar(32) DEFAULT 'online' NOT NULL COMMENT '状态',
  `maintainer_a` varchar(100) COMMENT '主岗维护人（账号）',
  `maintainer_b` varchar(100) COMMENT '备岗维护人（账号）',
  `dept_id` bigint(20) COMMENT '所属部门id',
  `dept_path` varchar(500) COMMENT '所属部门路径（冗余）',
  `project_name` varchar(100) COMMENT '所属项目',
  `ip` varchar(64) COMMENT 'IP',
  `attr_data` longtext COMMENT '扩展属性(JSON)',
  `source_system` varchar(64) DEFAULT 'cmdb' NOT NULL COMMENT '来源系统',
  `source_pk` varchar(200) COMMENT '来源主键',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  `modify_time` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`ci_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资源实例';

-- cmdb_rel_type（关系类型）
CREATE TABLE IF NOT EXISTS `cmdb_rel_type` (
  `rel_type_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '关系类型id',
  `rel_code` varchar(64) NOT NULL COMMENT '关系编码',
  `rel_name` varchar(100) NOT NULL COMMENT '关系名称',
  `from_type_id` bigint(20) NOT NULL COMMENT '起点资源类型id',
  `to_type_id` bigint(20) NOT NULL COMMENT '终点资源类型id',
  `direction` varchar(16) DEFAULT 'forward' NOT NULL COMMENT '方向',
  `sort_num` int(11) DEFAULT 0 NOT NULL COMMENT '序号',
  PRIMARY KEY (`rel_type_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='关系类型';

-- cmdb_ci_rel（资源关系实例）
CREATE TABLE IF NOT EXISTS `cmdb_ci_rel` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '主键',
  `from_ci_id` bigint(20) NOT NULL COMMENT '起点资源id',
  `rel_type_id` bigint(20) NOT NULL COMMENT '关系类型id',
  `to_ci_id` bigint(20) NOT NULL COMMENT '终点资源id',
  `attr_data` longtext COMMENT '扩展属性(JSON)',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资源关系实例';

-- cmdb_topo_template（拓扑场景）
CREATE TABLE IF NOT EXISTS `cmdb_topo_template` (
  `template_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '模板id',
  `ci_type_id` bigint(20) NOT NULL COMMENT '资源类型id',
  `name` varchar(100) NOT NULL COMMENT '场景名称',
  `is_default` tinyint(1) DEFAULT 0 NOT NULL COMMENT '是否默认',
  `is_active` tinyint(1) DEFAULT 1 NOT NULL COMMENT '是否启用',
  `config` longtext COMMENT '展开配置(JSON)',
  PRIMARY KEY (`template_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='拓扑场景';

-- cmdb_skill（AI 技能（SKILL.md））
CREATE TABLE IF NOT EXISTS `cmdb_skill` (
  `skill_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '技能id',
  `skill_code` varchar(64) NOT NULL COMMENT '技能编码',
  `name` varchar(100) NOT NULL COMMENT '技能名称',
  `description` varchar(500) COMMENT '技能描述（何时使用）',
  `version` varchar(32) COMMENT '版本',
  `source_type` varchar(32) DEFAULT 'local' NOT NULL COMMENT '来源 local/market',
  `content_md` longtext NOT NULL COMMENT 'SKILL.md 正文',
  `status` varchar(32) DEFAULT 'enabled' NOT NULL COMMENT '状态',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  `modify_time` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`skill_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 技能（SKILL.md）';

-- cmdb_mcp_server（MCP Server）
CREATE TABLE IF NOT EXISTS `cmdb_mcp_server` (
  `mcp_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT 'MCP id',
  `mcp_code` varchar(64) NOT NULL COMMENT 'MCP 编码',
  `name` varchar(100) NOT NULL COMMENT '名称',
  `transport` varchar(32) DEFAULT 'streamableHttp' NOT NULL COMMENT '传输方式',
  `url` varchar(300) COMMENT 'HTTP 地址',
  `command` varchar(200) COMMENT 'stdio 启动命令',
  `args` longtext COMMENT 'stdio 参数',
  `enabled_tools` longtext COMMENT '启用的工具名数组',
  `status` varchar(32) DEFAULT 'enabled' NOT NULL COMMENT '状态',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  `modify_time` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`mcp_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='MCP Server';

-- cmdb_plugin（Agent 插件）
CREATE TABLE IF NOT EXISTS `cmdb_plugin` (
  `plugin_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '插件id',
  `plugin_code` varchar(64) NOT NULL COMMENT '插件编码',
  `name` varchar(100) NOT NULL COMMENT '插件名称',
  `type` varchar(32) DEFAULT 'agent' NOT NULL COMMENT '插件类型',
  `entry` varchar(200) COMMENT '入口',
  `config` longtext COMMENT '插件配置',
  `status` varchar(32) DEFAULT 'enabled' NOT NULL COMMENT '状态',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  `modify_time` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`plugin_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Agent 插件';

-- cmdb_ai_grant（AI 能力授权下放）
CREATE TABLE IF NOT EXISTS `cmdb_ai_grant` (
  `grant_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '授权id',
  `subject_type` varchar(16) NOT NULL COMMENT '主体类型 dept/role/user',
  `subject_id` varchar(100) NOT NULL COMMENT '主体id',
  `target_type` varchar(16) NOT NULL COMMENT '目标类型 skill/mcp/plugin',
  `target_code` varchar(64) NOT NULL COMMENT '目标编码',
  `scope` varchar(32) DEFAULT 'dept' NOT NULL COMMENT '数据范围 all/dept/dept_sub/self',
  `granted_by` varchar(100) COMMENT '授权人',
  `granted_at` datetime NOT NULL COMMENT '授权时间',
  `expire_at` datetime COMMENT '过期时间',
  PRIMARY KEY (`grant_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 能力授权下放';

-- cmdb_feishu_channel（飞书机器人通道）
CREATE TABLE IF NOT EXISTS `cmdb_feishu_channel` (
  `channel_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '通道id',
  `channel_code` varchar(64) NOT NULL COMMENT '通道编码',
  `name` varchar(100) NOT NULL COMMENT '名称',
  `app_id` varchar(100) NOT NULL COMMENT '飞书应用id',
  `app_secret_ref` varchar(200) COMMENT '密钥引用（不存明文）',
  `bot_name` varchar(100) COMMENT '机器人名称',
  `agent_ids` longtext COMMENT '放开的技能编码数组',
  `data_scope` varchar(32) DEFAULT 'self' NOT NULL COMMENT '默认数据范围',
  `reply_mode` varchar(32) DEFAULT 'stream' NOT NULL COMMENT '回复方式',
  `status` varchar(32) DEFAULT 'enabled' NOT NULL COMMENT '状态',
  `create_time` datetime NOT NULL COMMENT '创建时间',
  `modify_time` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`channel_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='飞书机器人通道';

-- cmdb_feishu_grant（飞书授权规则）
CREATE TABLE IF NOT EXISTS `cmdb_feishu_grant` (
  `grant_id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '授权id',
  `channel_id` bigint(20) NOT NULL COMMENT '通道id',
  `subject_type` varchar(16) NOT NULL COMMENT '主体类型 dept/role/user',
  `subject_id` varchar(100) NOT NULL COMMENT '主体id',
  `agent_ids` longtext COMMENT '允许的技能编码数组',
  `data_scope` varchar(32) DEFAULT 'dept' NOT NULL COMMENT '数据范围',
  `enabled` tinyint(1) DEFAULT 1 NOT NULL COMMENT '是否启用',
  `granted_by` varchar(100) COMMENT '授权人',
  `granted_at` datetime NOT NULL COMMENT '授权时间',
  `expire_at` datetime COMMENT '过期时间',
  PRIMARY KEY (`grant_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='飞书授权规则';

-- cmdb_feishu_identity（飞书身份映射）
CREATE TABLE IF NOT EXISTS `cmdb_feishu_identity` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '主键',
  `channel_id` bigint(20) NOT NULL COMMENT '通道id',
  `open_id` varchar(128) NOT NULL COMMENT '飞书 open_id（应用维度）',
  `feishu_user_id` varchar(128) COMMENT '飞书 user_id',
  `union_id` varchar(128) COMMENT '飞书 union_id',
  `account` varchar(100) COMMENT '平台账号',
  `bound_at` datetime NOT NULL COMMENT '绑定时间',
  `last_seen_at` datetime COMMENT '最后活跃时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='飞书身份映射';

-- 索引
CREATE UNIQUE INDEX uk_cmdb_ci_type_typecode ON `cmdb_ci_type` (`type_code`);
CREATE INDEX idx_cmdb_dept_deptpath ON `cmdb_dept` (`dept_path`);
CREATE INDEX idx_cmdb_dept_platformdeptid ON `cmdb_dept` (`platform_dept_id`);
CREATE INDEX idx_cmdb_dept_parentid ON `cmdb_dept` (`parent_id`);
CREATE INDEX idx_cmdb_ci_citypeid ON `cmdb_ci` (`ci_type_id`);
CREATE INDEX idx_cmdb_ci_maintainera ON `cmdb_ci` (`maintainer_a`);
CREATE INDEX idx_cmdb_ci_maintainerb ON `cmdb_ci` (`maintainer_b`);
CREATE INDEX idx_cmdb_ci_deptpath ON `cmdb_ci` (`dept_path`);
CREATE UNIQUE INDEX uk_cmdb_ci_sourcesystem_sourcepk ON `cmdb_ci` (`source_system`, `source_pk`);
CREATE UNIQUE INDEX uk_cmdb_rel_type_relcode ON `cmdb_rel_type` (`rel_code`);
CREATE INDEX idx_cmdb_ci_rel_fromciid ON `cmdb_ci_rel` (`from_ci_id`);
CREATE INDEX idx_cmdb_ci_rel_tociid ON `cmdb_ci_rel` (`to_ci_id`);
CREATE UNIQUE INDEX uk_cmdb_ci_rel_fromciid_reltypeid_tociid ON `cmdb_ci_rel` (`from_ci_id`, `rel_type_id`, `to_ci_id`);
CREATE INDEX idx_cmdb_topo_template_citypeid ON `cmdb_topo_template` (`ci_type_id`);
CREATE UNIQUE INDEX uk_cmdb_skill_skillcode ON `cmdb_skill` (`skill_code`);
CREATE UNIQUE INDEX uk_cmdb_mcp_server_mcpcode ON `cmdb_mcp_server` (`mcp_code`);
CREATE UNIQUE INDEX uk_cmdb_plugin_plugincode ON `cmdb_plugin` (`plugin_code`);
CREATE UNIQUE INDEX uk_cmdb_ai_grant_subjecttype_subjectid_targetty ON `cmdb_ai_grant` (`subject_type`, `subject_id`, `target_type`, `target_code`);
CREATE UNIQUE INDEX uk_cmdb_feishu_channel_channelcode ON `cmdb_feishu_channel` (`channel_code`);
CREATE UNIQUE INDEX uk_cmdb_feishu_grant_channelid_subjecttype_subjecti ON `cmdb_feishu_grant` (`channel_id`, `subject_type`, `subject_id`);
CREATE UNIQUE INDEX uk_cmdb_feishu_identity_channelid_openid ON `cmdb_feishu_identity` (`channel_id`, `open_id`);

-- =====================================================================
-- CMDB 演示数据 —— MySQL
-- 部门 / 资源类型 / 关系类型 / 拓扑场景 / 资源实例 / 资源关系
-- 维护人账号取自 auth-all.sys_user.account，可直接登录验证个人大盘
-- =====================================================================

-- 部门
INSERT INTO cmdb_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num, isvalid) VALUES (1, 'D-RD', '研发中心', 0, '研发中心', '研发中心', 1, 1);
INSERT INTO cmdb_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num, isvalid) VALUES (2, 'D-RD-PLAT', '平台组', 1, '研发中心/平台组', '研发中心/平台组', 2, 1);
INSERT INTO cmdb_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num, isvalid) VALUES (3, 'D-RD-DATA', '数据组', 1, '研发中心/数据组', '研发中心/数据组', 3, 1);
INSERT INTO cmdb_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num, isvalid) VALUES (4, 'D-TEST', '测试部', 0, '测试部', '测试部', 4, 1);
INSERT INTO cmdb_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num, isvalid) VALUES (5, 'D-OPS', '运维部', 0, '运维部', '运维部', 5, 1);

-- 资源类型
INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) VALUES (1, 'APP', '应用系统', NULL, 'icon-yingyong', 1, 1);
INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) VALUES (2, 'DB', '数据库', NULL, 'icon-shujuku', 2, 1);
INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) VALUES (3, 'MIDDLE', '中间件', NULL, 'icon-zhongjianjian', 3, 1);
INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) VALUES (4, 'VM', '虚拟机', NULL, 'icon-xuniji', 4, 1);
INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) VALUES (5, 'PHYSICAL', '物理机', NULL, 'icon-wuliji', 5, 1);
INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) VALUES (6, 'LB', '负载均衡', NULL, 'icon-fuzai', 6, 1);

-- 关系类型
INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) VALUES (1, 'APP_DB', '应用-数据库', 1, 2, 'forward', 1);
INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) VALUES (2, 'APP_MIDDLE', '应用-中间件', 1, 3, 'forward', 2);
INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) VALUES (3, 'MIDDLE_VM', '中间件-虚拟机', 3, 4, 'forward', 3);
INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) VALUES (4, 'DB_VM', '数据库-虚拟机', 2, 4, 'forward', 4);
INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) VALUES (5, 'VM_PHYSICAL', '虚拟机-物理机', 4, 5, 'forward', 5);
INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) VALUES (6, 'APP_LB', '应用-负载均衡', 1, 6, 'forward', 6);

-- 拓扑场景
INSERT INTO cmdb_topo_template (template_id, ci_type_id, name, is_default, is_active, config) VALUES (1, 1, '应用系统全链路拓扑', 1, 1, '{"layers":[{"rel_type_ids":[1,2,6],"depth":1},{"rel_type_ids":[3,4],"depth":2},{"rel_type_ids":[5],"depth":3}],"max_nodes":80}');
INSERT INTO cmdb_topo_template (template_id, ci_type_id, name, is_default, is_active, config) VALUES (2, 5, '物理机承载拓扑', 1, 1, '{"layers":[{"rel_type_ids":[5],"depth":1}],"max_nodes":60}');
INSERT INTO cmdb_topo_template (template_id, ci_type_id, name, is_default, is_active, config) VALUES (3, 1, '应用直连拓扑', 0, 1, '{"layers":[{"rel_type_ids":[1,2],"depth":1}],"max_nodes":40}');

-- 资源实例
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-001', '宿主机-phy-001', 'online', 'hmwang24', 'E0028517', 4, '测试部', '商城', '172.20.4.1', '{"cpu": "64C", "mem": "256G", "idc": "A栋3层", "sn": "SN000001"}', 'cmdb', 'PHY-001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-002', '宿主机-phy-002', 'online', 'admin', 'space', 3, '研发中心/数据组', '商城', '172.20.3.2', '{"cpu": "16C", "mem": "256G", "idc": "A栋3层", "sn": "SN000002"}', 'cmdb', 'PHY-002', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-003', '宿主机-phy-003', 'online', 'E0028517', 'space', 5, '运维部', '运维', '172.20.5.3', '{"cpu": "32C", "mem": "256G", "idc": "A栋3层", "sn": "SN000003"}', 'cmdb', 'PHY-003', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-004', '宿主机-phy-004', 'online', 'space', 'test-log', 2, '研发中心/平台组', '基础平台', '172.20.2.4', '{"cpu": "64C", "mem": "256G", "idc": "B栋2层", "sn": "SN000004"}', 'cmdb', 'PHY-004', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-005', '宿主机-phy-005', 'online', 'test-log', 'hmwang24', 2, '研发中心/平台组', '商城', '172.20.2.5', '{"cpu": "16C", "mem": "256G", "idc": "A栋3层", "sn": "SN000005"}', 'cmdb', 'PHY-005', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-006', '宿主机-phy-006', 'offline', 'admin', 'admin', 5, '运维部', '商城', '172.20.5.6', '{"cpu": "64C", "mem": "256G", "idc": "A栋3层", "sn": "SN000006"}', 'cmdb', 'PHY-006', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-007', '宿主机-phy-007', 'offline', 'admin', 'admin', 4, '测试部', '商城', '172.20.4.7', '{"cpu": "32C", "mem": "256G", "idc": "B栋2层", "sn": "SN000007"}', 'cmdb', 'PHY-007', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-008', '宿主机-phy-008', 'offline', 'E0028517', 'E0028517', 4, '测试部', '运维', '172.20.4.8', '{"cpu": "32C", "mem": "256G", "idc": "A栋3层", "sn": "SN000008"}', 'cmdb', 'PHY-008', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-009', '宿主机-phy-009', 'offline', 'hmwang24', 'space', 5, '运维部', '运维', '172.20.5.9', '{"cpu": "16C", "mem": "256G", "idc": "B栋2层", "sn": "SN000009"}', 'cmdb', 'PHY-009', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-010', '宿主机-phy-010', 'online', 'hmwang24', 'E0028517', 2, '研发中心/平台组', '商城', '172.20.2.10', '{"cpu": "64C", "mem": "256G", "idc": "A栋3层", "sn": "SN000010"}', 'cmdb', 'PHY-010', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-011', '宿主机-phy-011', 'online', 'test-log', 'admin', 2, '研发中心/平台组', '运维', '172.20.2.11', '{"cpu": "32C", "mem": "256G", "idc": "A栋3层", "sn": "SN000011"}', 'cmdb', 'PHY-011', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (5, 'PHY-012', '宿主机-phy-012', 'online', 'hmwang24', 'admin', 4, '测试部', '基础平台', '172.20.4.12', '{"cpu": "64C", "mem": "256G", "idc": "B栋2层", "sn": "SN000012"}', 'cmdb', 'PHY-012', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-001', '虚拟机-vm-001', 'online', 'hmwang24', 'test-log', 5, '运维部', '内部系统', '10.20.5.1', '{"vcpu": 8, "mem": "32G", "os": "Kylin V10"}', 'cmdb', 'VM-001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-002', '虚拟机-vm-002', 'offline', 'hmwang24', 'test-log', 4, '测试部', '商城', '10.20.4.2', '{"vcpu": 4, "mem": "16G", "os": "Kylin V10"}', 'cmdb', 'VM-002', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-003', '虚拟机-vm-003', 'online', 'E0028517', 'space', 2, '研发中心/平台组', '内部系统', '10.20.2.3', '{"vcpu": 4, "mem": "16G", "os": "Kylin V10"}', 'cmdb', 'VM-003', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-004', '虚拟机-vm-004', 'offline', 'hmwang24', 'space', 4, '测试部', '商城', '10.20.4.4', '{"vcpu": 8, "mem": "16G", "os": "Ubuntu 22.04"}', 'cmdb', 'VM-004', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-005', '虚拟机-vm-005', 'online', 'E0028517', 'E0028517', 2, '研发中心/平台组', '基础平台', '10.20.2.5', '{"vcpu": 16, "mem": "32G", "os": "CentOS 7.9"}', 'cmdb', 'VM-005', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-006', '虚拟机-vm-006', 'offline', 'space', 'space', 4, '测试部', '内部系统', '10.20.4.6', '{"vcpu": 8, "mem": "16G", "os": "CentOS 7.9"}', 'cmdb', 'VM-006', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-007', '虚拟机-vm-007', 'online', 'space', 'E0028517', 2, '研发中心/平台组', '商城', '10.20.2.7', '{"vcpu": 4, "mem": "8G", "os": "Kylin V10"}', 'cmdb', 'VM-007', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-008', '虚拟机-vm-008', 'online', 'space', 'space', 3, '研发中心/数据组', '基础平台', '10.20.3.8', '{"vcpu": 8, "mem": "32G", "os": "Kylin V10"}', 'cmdb', 'VM-008', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-009', '虚拟机-vm-009', 'online', 'E0028517', 'E0028517', 2, '研发中心/平台组', '内部系统', '10.20.2.9', '{"vcpu": 8, "mem": "32G", "os": "Kylin V10"}', 'cmdb', 'VM-009', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-010', '虚拟机-vm-010', 'online', 'hmwang24', 'hmwang24', 2, '研发中心/平台组', '基础平台', '10.20.2.10', '{"vcpu": 4, "mem": "8G", "os": "Ubuntu 22.04"}', 'cmdb', 'VM-010', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-011', '虚拟机-vm-011', 'online', 'test-log', 'hmwang24', 5, '运维部', '基础平台', '10.20.5.11', '{"vcpu": 4, "mem": "32G", "os": "Ubuntu 22.04"}', 'cmdb', 'VM-011', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-012', '虚拟机-vm-012', 'online', 'admin', 'admin', 4, '测试部', '内部系统', '10.20.4.12', '{"vcpu": 8, "mem": "8G", "os": "Ubuntu 22.04"}', 'cmdb', 'VM-012', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-013', '虚拟机-vm-013', 'online', 'hmwang24', 'E0028517', 4, '测试部', '内部系统', '10.20.4.13', '{"vcpu": 16, "mem": "8G", "os": "Kylin V10"}', 'cmdb', 'VM-013', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-014', '虚拟机-vm-014', 'online', 'hmwang24', 'E0028517', 2, '研发中心/平台组', '内部系统', '10.20.2.14', '{"vcpu": 16, "mem": "8G", "os": "Kylin V10"}', 'cmdb', 'VM-014', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-015', '虚拟机-vm-015', 'online', 'space', 'admin', 3, '研发中心/数据组', '内部系统', '10.20.3.15', '{"vcpu": 8, "mem": "32G", "os": "CentOS 7.9"}', 'cmdb', 'VM-015', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-016', '虚拟机-vm-016', 'online', 'space', 'hmwang24', 4, '测试部', '基础平台', '10.20.4.16', '{"vcpu": 4, "mem": "32G", "os": "Kylin V10"}', 'cmdb', 'VM-016', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-017', '虚拟机-vm-017', 'online', 'admin', 'test-log', 4, '测试部', '基础平台', '10.20.4.17', '{"vcpu": 4, "mem": "16G", "os": "Ubuntu 22.04"}', 'cmdb', 'VM-017', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-018', '虚拟机-vm-018', 'offline', 'hmwang24', 'space', 4, '测试部', '基础平台', '10.20.4.18', '{"vcpu": 16, "mem": "32G", "os": "Kylin V10"}', 'cmdb', 'VM-018', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-019', '虚拟机-vm-019', 'online', 'admin', 'admin', 4, '测试部', '运维', '10.20.4.19', '{"vcpu": 4, "mem": "8G", "os": "CentOS 7.9"}', 'cmdb', 'VM-019', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-020', '虚拟机-vm-020', 'online', 'admin', 'hmwang24', 2, '研发中心/平台组', '内部系统', '10.20.2.20', '{"vcpu": 8, "mem": "8G", "os": "CentOS 7.9"}', 'cmdb', 'VM-020', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-021', '虚拟机-vm-021', 'offline', 'hmwang24', 'hmwang24', 2, '研发中心/平台组', '内部系统', '10.20.2.21', '{"vcpu": 8, "mem": "16G", "os": "Kylin V10"}', 'cmdb', 'VM-021', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-022', '虚拟机-vm-022', 'online', 'space', 'test-log', 5, '运维部', '基础平台', '10.20.5.22', '{"vcpu": 8, "mem": "16G", "os": "Ubuntu 22.04"}', 'cmdb', 'VM-022', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-023', '虚拟机-vm-023', 'online', 'hmwang24', 'hmwang24', 5, '运维部', '基础平台', '10.20.5.23', '{"vcpu": 8, "mem": "8G", "os": "CentOS 7.9"}', 'cmdb', 'VM-023', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (4, 'VM-024', '虚拟机-vm-024', 'offline', 'hmwang24', 'space', 5, '运维部', '商城', '10.20.5.24', '{"vcpu": 16, "mem": "16G", "os": "CentOS 7.9"}', 'cmdb', 'VM-024', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-001', 'Redis-01', 'offline', 'test-log', 'test-log', 5, '运维部', '商城', '10.30.5.1', '{"port": 8080, "version": "1.24"}', 'cmdb', 'MID-001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-002', 'Nginx-02', 'online', 'admin', 'space', 5, '运维部', '商城', '10.30.5.2', '{"port": 9092, "version": "7.0"}', 'cmdb', 'MID-002', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-003', 'RabbitMQ-03', 'offline', 'space', 'E0028517', 2, '研发中心/平台组', '基础平台', '10.30.2.3', '{"port": 9200, "version": "7.0"}', 'cmdb', 'MID-003', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-004', 'Nginx-04', 'online', 'space', 'admin', 5, '运维部', '基础平台', '10.30.5.4', '{"port": 8080, "version": "1.24"}', 'cmdb', 'MID-004', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-005', 'Nginx-05', 'online', 'test-log', 'hmwang24', 3, '研发中心/数据组', '基础平台', '10.30.3.5', '{"port": 9092, "version": "1.24"}', 'cmdb', 'MID-005', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-006', 'Tomcat-06', 'online', 'E0028517', 'admin', 5, '运维部', '基础平台', '10.30.5.6', '{"port": 8080, "version": "7.0"}', 'cmdb', 'MID-006', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-007', 'Elasticsearch-07', 'online', 'test-log', 'hmwang24', 5, '运维部', '基础平台', '10.30.5.7', '{"port": 8080, "version": "7.0"}', 'cmdb', 'MID-007', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-008', 'Elasticsearch-08', 'online', 'admin', 'hmwang24', 5, '运维部', '运维', '10.30.5.8', '{"port": 9092, "version": "1.24"}', 'cmdb', 'MID-008', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-009', 'Nginx-09', 'online', 'hmwang24', 'admin', 5, '运维部', '商城', '10.30.5.9', '{"port": 9092, "version": "1.24"}', 'cmdb', 'MID-009', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-010', 'Redis-10', 'online', 'E0028517', 'hmwang24', 3, '研发中心/数据组', '商城', '10.30.3.10', '{"port": 9092, "version": "7.0"}', 'cmdb', 'MID-010', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-011', 'Nginx-11', 'offline', 'test-log', 'admin', 2, '研发中心/平台组', '商城', '10.30.2.11', '{"port": 9092, "version": "7.0"}', 'cmdb', 'MID-011', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (3, 'MID-012', 'Redis-12', 'online', 'space', 'admin', 2, '研发中心/平台组', '基础平台', '10.30.2.12', '{"port": 8080, "version": "1.24"}', 'cmdb', 'MID-012', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-001', 'Oracle实例-01', 'online', 'space', 'test-log', 2, '研发中心/平台组', '内部系统', '10.40.2.1', '{"engine": "MySQL", "size": "2T", "ha": false}', 'cmdb', 'DB-001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-002', 'PostgreSQL实例-02', 'online', 'test-log', 'test-log', 2, '研发中心/平台组', '基础平台', '10.40.2.2', '{"engine": "Oracle", "size": "2T", "ha": false}', 'cmdb', 'DB-002', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-003', 'MySQL实例-03', 'online', 'admin', 'admin', 3, '研发中心/数据组', '内部系统', '10.40.3.3', '{"engine": "Oracle", "size": "512G", "ha": false}', 'cmdb', 'DB-003', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-004', 'MySQL实例-04', 'online', 'test-log', 'hmwang24', 3, '研发中心/数据组', '基础平台', '10.40.3.4', '{"engine": "MongoDB", "size": "512G", "ha": false}', 'cmdb', 'DB-004', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-005', 'Oracle实例-05', 'online', 'admin', 'space', 4, '测试部', '基础平台', '10.40.4.5', '{"engine": "TiDB", "size": "512G", "ha": true}', 'cmdb', 'DB-005', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-006', 'MySQL实例-06', 'online', 'E0028517', 'test-log', 2, '研发中心/平台组', '商城', '10.40.2.6', '{"engine": "MongoDB", "size": "512G", "ha": false}', 'cmdb', 'DB-006', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-007', 'TiDB实例-07', 'online', 'test-log', 'admin', 3, '研发中心/数据组', '基础平台', '10.40.3.7', '{"engine": "MySQL", "size": "2T", "ha": true}', 'cmdb', 'DB-007', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (2, 'DB-008', 'PostgreSQL实例-08', 'online', 'test-log', 'test-log', 4, '测试部', '基础平台', '10.40.4.8', '{"engine": "MySQL", "size": "512G", "ha": true}', 'cmdb', 'DB-008', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (6, 'LB-001', '负载均衡-lb-01', 'online', 'admin', 'hmwang24', 5, '运维部', '运维', '10.50.5.1', '{"vip": "172.30.0.11", "bandwidth": "100M"}', 'cmdb', 'LB-001', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (6, 'LB-002', '负载均衡-lb-02', 'online', 'test-log', 'E0028517', 5, '运维部', '运维', '10.50.5.2', '{"vip": "172.30.0.12", "bandwidth": "100M"}', 'cmdb', 'LB-002', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (6, 'LB-003', '负载均衡-lb-03', 'offline', 'space', 'space', 2, '研发中心/平台组', '商城', '10.50.2.3', '{"vip": "172.30.0.13", "bandwidth": "100M"}', 'cmdb', 'LB-003', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-ORDER', '订单中心', 'online', 'admin', 'hmwang24', 2, '研发中心/平台组', '商城', NULL, '{"owner": "admin", "backup": "hmwang24", "level": "P2", "online_date": "2025-09-21"}', 'cmdb', 'APP-ORDER', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-PAY', '支付网关', 'online', 'hmwang24', 'E0028517', 2, '研发中心/平台组', '商城', NULL, '{"owner": "hmwang24", "backup": "E0028517", "level": "P1", "online_date": "2025-04-17"}', 'cmdb', 'APP-PAY', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-USER', '用户中心', 'online', 'E0028517', 'admin', 3, '研发中心/数据组', '基础平台', NULL, '{"owner": "E0028517", "backup": "admin", "level": "P2", "online_date": "2025-11-06"}', 'cmdb', 'APP-USER', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-REPORT', '报表平台', 'online', 'admin', 'space', 3, '研发中心/数据组', '基础平台', NULL, '{"owner": "admin", "backup": "space", "level": "P2", "online_date": "2025-02-03"}', 'cmdb', 'APP-REPORT', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-LOGS', '日志检索', 'online', 'space', 'test-log', 3, '研发中心/数据组', '基础平台', NULL, '{"owner": "space", "backup": "test-log", "level": "P0", "online_date": "2025-01-02"}', 'cmdb', 'APP-LOGS', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-MON', '监控告警', 'online', 'test-log', 'admin', 5, '运维部', '运维', NULL, '{"owner": "test-log", "backup": "admin", "level": "P0", "online_date": "2025-12-24"}', 'cmdb', 'APP-MON', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-CRM', '客户管理', 'online', 'test-log', 'hmwang24', 4, '测试部', '内部系统', NULL, '{"owner": "test-log", "backup": "hmwang24", "level": "P0", "online_date": "2025-01-04"}', 'cmdb', 'APP-CRM', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) VALUES (1, 'APP-WMS', '仓储管理', 'online', 'space', 'E0028517', 4, '测试部', '内部系统', NULL, '{"owner": "space", "backup": "E0028517", "level": "P1", "online_date": "2025-01-13"}', 'cmdb', 'APP-WMS', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);

-- 资源关系（拓扑边）
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (13, 5, 5, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (14, 5, 5, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (15, 5, 10, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (16, 5, 6, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (17, 5, 5, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (18, 5, 3, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (19, 5, 8, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (20, 5, 2, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (21, 5, 12, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (22, 5, 9, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (23, 5, 4, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (24, 5, 11, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (25, 5, 9, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (26, 5, 10, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (27, 5, 4, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (28, 5, 9, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (29, 5, 3, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (30, 5, 11, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (31, 5, 11, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (32, 5, 10, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (33, 5, 6, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (34, 5, 9, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (35, 5, 12, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (36, 5, 4, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (37, 3, 34, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (37, 3, 21, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (38, 3, 18, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (39, 3, 27, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (40, 3, 13, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (41, 3, 31, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (41, 3, 24, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (42, 3, 32, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (43, 3, 25, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (44, 3, 23, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (44, 3, 20, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (45, 3, 21, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (45, 3, 32, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (46, 3, 14, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (46, 3, 22, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (47, 3, 31, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (48, 3, 21, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (48, 3, 19, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (49, 4, 27, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (49, 4, 28, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (50, 4, 24, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (51, 4, 30, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (52, 4, 28, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (53, 4, 25, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (54, 4, 30, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (55, 4, 34, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (55, 4, 25, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (56, 4, 15, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (60, 1, 52, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (60, 1, 49, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (60, 2, 48, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (60, 2, 42, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (61, 1, 55, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (61, 1, 51, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (61, 2, 44, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (61, 2, 41, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (61, 6, 57, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (62, 1, 51, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (62, 1, 55, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (62, 2, 44, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (62, 6, 59, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (63, 1, 54, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (63, 2, 45, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (63, 2, 41, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (63, 6, 57, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (64, 1, 54, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (64, 2, 48, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (65, 1, 54, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (65, 2, 47, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (65, 6, 59, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (66, 1, 54, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (66, 1, 53, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (66, 2, 37, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (67, 1, 54, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (67, 2, 48, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (67, 2, 47, CURRENT_TIMESTAMP);
INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) VALUES (67, 6, 59, CURRENT_TIMESTAMP);

COMMIT;
