-- =====================================================================
-- CMDB AI 能力初始化：内置技能 + 内置 MCP Server
-- 双方言通用（MySQL / Oracle）
-- =====================================================================

-- 1) 资源归属查询技能
INSERT INTO cmdb_skill (skill_code, name, description, version, source_type, content_md, status, create_time, modify_time)
SELECT 'cmdb-resource-query', '资源归属查询',
       '资源归属查询专家。当用户询问「谁负责 X」「某资源的主备岗是谁」「这个 IP 是谁的」时使用。',
       '1.0.0', 'local',
       '# 资源归属查询

1. 先用 `cmdb_search` 或 `cmdb_list_resources` 按名称 / 编码 / IP 定位资源，确认唯一性。
2. 用 `cmdb_get_maintainer` 取 `maintainer_a`（主岗）与 `maintainer_b`（备岗）。
3. 输出：资源名称与类型、主岗、备岗、所属部门路径、状态、IP。
4. **引用必须指向本轮工具真实返回的证据**，查不到就直说查不到。',
       'enabled', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM cmdb_skill WHERE skill_code = 'cmdb-resource-query');

-- 2) 拓扑下钻技能
INSERT INTO cmdb_skill (skill_code, name, description, version, source_type, content_md, status, create_time, modify_time)
SELECT 'cmdb-topology-explorer', '拓扑下钻分析',
       '拓扑分析专家。当用户询问「某应用的依赖」「订单中心跑在哪台机器上」「数据库的宿主机是谁」时使用。',
       '1.0.0', 'local',
       '# 拓扑下钻

1. 用 `cmdb_search` 定位起始资源（应用系统优先）。
2. 用 `cmdb_topology` 展开拓扑，层级为「应用 → 数据库/中间件 → 虚拟机 → 物理机」。
3. 输出按层级分组：直接依赖（数据库/中间件）、承载虚拟机、底层物理机。
4. 同时给出每个节点的维护人，便于判断该找谁。',
       'enabled', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM cmdb_skill WHERE skill_code = 'cmdb-topology-explorer');

-- 3) 资产统计技能
INSERT INTO cmdb_skill (skill_code, name, description, version, source_type, content_md, status, create_time, modify_time)
SELECT 'cmdb-asset-statistics', '资产统计分析师',
       '资源统计专家。当用户询问「我维护了多少资源」「某部门有多少台机器」「主备岗分布」时使用。',
       '1.0.0', 'local',
       '# 资源统计

1. 个人口径：用 `cmdb_stat_my`，区分主岗（maintainer_a）与备岗（maintainer_b）。
2. 部门口径：用 `cmdb_stat_dept`，部门统计含所有子部门（按 dept_path 前缀匹配）。
3. 输出按资源类型给出数量，并说明统计口径（是否含子部门、是否含备岗）。
4. 数据只来自工具返回，不要自行推算。',
       'enabled', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM cmdb_skill WHERE skill_code = 'cmdb-asset-statistics');

-- 4) 内置 MCP Server（本进程提供）
INSERT INTO cmdb_mcp_server (mcp_code, name, transport, url, command, args, enabled_tools, status, create_time, modify_time)
SELECT 'cmdb-local', 'CMDB 内置 MCP Server', 'streamableHttp',
       'http://127.0.0.1:9071/mcp', NULL, NULL,
       '["cmdb_search","cmdb_get_maintainer","cmdb_topology","cmdb_stat_my","cmdb_stat_dept","cmdb_list_resources"]',
       'enabled', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
  FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM cmdb_mcp_server WHERE mcp_code = 'cmdb-local');

COMMIT;
