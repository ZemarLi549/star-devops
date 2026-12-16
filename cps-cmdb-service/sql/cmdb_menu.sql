-- =====================================================================
-- CMDB 智能查询：auth-all 侧的菜单与接口权限点
--
-- 菜单 id 段：700（700~799 归 CMDB 模块，DEPLOY_MODULE.remark = '700'）
-- 依赖：sys_menu / sys_menu_resource / sys_role_menu / sys_config
-- 双方言通用：MySQL 与 Oracle 都支持 CURRENT_TIMESTAMP / DUAL
-- =====================================================================

-- 1) 模块登记（菜单 id 段起点 700）
INSERT INTO sys_config (id, parent_id, property_type, property_key, property_value, sort_num, isvalid, remark)
SELECT 20, 0, 'DEPLOY_MODULE', 'cmdb', 'CMDB智能查询', 0, 1, '700'
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_config WHERE property_type = 'DEPLOY_MODULE' AND property_key = 'cmdb');

-- 2) 菜单
INSERT INTO sys_menu (menu_id, menu_name, parent_id, module_type, menu_path, isgroup, ismenu, isoutlink, icon, sort_num, isdefault, isvalid, create_user, modify_user, menu_no)
SELECT 700, 'CMDB 智能查询', 0, 'RESOURCE_CONTROL', '/cmdb-resource-ops', 0, 1, 0, 'icon-cmdb', 5, 0, 1, 1, 1, 'cmdb'
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_no = 'cmdb');

-- 3) 菜单绑定给已有的空间管理员 / 管理员角色
INSERT INTO sys_role_menu (role_id, menu_id, create_time)
SELECT r.role_id, m.menu_id, CURRENT_TIMESTAMP
  FROM sys_role r, sys_menu m
 WHERE m.menu_no = 'cmdb' AND r.role_id IN (2, 3)
   AND NOT EXISTS (SELECT 1 FROM sys_role_menu rm WHERE rm.role_id = r.role_id AND rm.menu_id = m.menu_id);

-- 4) 接口权限点（CMDB 服务在调用 auth-all 解析身份后，按这张表做接口级校验）
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/ci-types', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/ci-types');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/dept-tree', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/dept-tree');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/ci', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/ci' AND method = 'GET');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/search', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/search');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/stat/my', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/stat/my');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/stat/dept', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/stat/dept');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/ci/detail', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/ci/detail');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/ci/relations', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/ci/relations');
INSERT INTO sys_menu_resource (menu_id, method, path, create_time)
SELECT 700, 'GET', '/api/cmdb/ci/topo', CURRENT_TIMESTAMP FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu_resource WHERE path = '/api/cmdb/ci/topo');

-- 5) 菜单：AI 能力管理台
INSERT INTO sys_menu (menu_id, menu_name, parent_id, module_type, menu_path, isgroup, ismenu, isoutlink, icon, sort_num, isdefault, isvalid, create_user, modify_user, menu_no)
SELECT 701, 'AI 能力管理', 0, 'RESOURCE_CONTROL', '/cmdb-admin', 0, 1, 0, 'icon-ai', 1, 0, 1, 1, 1, 'cmdb-admin'
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_no = 'cmdb-admin');

INSERT INTO sys_role_menu (role_id, menu_id, create_time)
SELECT r.role_id, m.menu_id, CURRENT_TIMESTAMP
  FROM sys_role r, sys_menu m
 WHERE m.menu_no = 'cmdb-admin' AND r.role_id IN (2, 3)
   AND NOT EXISTS (SELECT 1 FROM sys_role_menu rm WHERE rm.role_id = r.role_id AND rm.menu_id = m.menu_id);


COMMIT;
