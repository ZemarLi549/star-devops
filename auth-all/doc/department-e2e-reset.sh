#!/bin/bash
# 重置部门 RBAC 自测用到的数据，保证 e2e 脚本可重复执行。
#
# 只清「自测脚本自己造的数据」：
#   - 部门：dept_code = 'E2E-RD'（自测建的一级部门）与 dept_name = 'E2E前端组'
#   - 账号：deptuser
# **不动** CMDB 部门树同步过来的正式部门（remark = 'CMDB 部门树同步'），
# 否则 cmdb_dept.platform_dept_id 与 sys_department 的关联会被打断。
set -e

MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
MYSQL_USER="${MYSQL_USER:-root}"
MYSQL_PASSWORD="${MYSQL_PASSWORD:-123456}"
MYSQL_DB="${MYSQL_DB:-aiops_resource}"

PGPASSWORD="${PGPASSWORD:-lzx666666}" psql -h "${PG_HOST:-192.168.32.128}" -p "${PG_PORT:-5432}" \
  -U "${PG_USER:-postgres}" -d "${PG_DB:-aiops_resource}" -v ON_ERROR_STOP=1 <<'SQL'
DELETE FROM sys_user_department WHERE user_id IN (SELECT user_id FROM sys_user WHERE account='deptuser');
DELETE FROM sys_department_role WHERE dept_id IN (SELECT dept_id FROM sys_department WHERE dept_code='E2E-RD' OR dept_name LIKE 'E2E%');
DELETE FROM sys_user_role WHERE user_id IN (SELECT user_id FROM sys_user WHERE account='deptuser');
DELETE FROM sys_user_work_space WHERE user_id IN (SELECT user_id FROM sys_user WHERE account='deptuser');
DELETE FROM sys_user WHERE account='deptuser';
DELETE FROM sys_department WHERE dept_code='E2E-RD' OR dept_name LIKE 'E2E%';
SQL

echo "reset done"
