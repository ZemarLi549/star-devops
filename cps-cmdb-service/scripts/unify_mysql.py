#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把整套 CMDB / auth-all 的库统一到 MySQL。

背景：
  之前为了验证 Oracle 兼容性，auth-all 与 CMDB 资源库都临时指向了 Oracle。
  现在按决定统一回 MySQL：
    - aiops_resource  承载 平台 RBAC（sys_*）+ CMDB 资源（cmdb_ci / cmdb_rel ...）
    - cmdb_ai         承载 AI 能力层（skill / mcp / plugin / grant / feishu_*）

本脚本做四件事（全部幂等）：
  1. 补齐 cmdb_dept 的 platform_dept_id / create_time / modify_time，
     并用 platform_dept_id = dept_id 回填，让两棵部门树对齐
  2. 播种平台部门树 sys_department（5 个部门）
  3. 播种 sys_user_department（人员绑定部门）与 sys_department_role（部门绑定角色）
  4. 清掉 aiops_resource 里残留的 AI 表副本（真正的数据在 cmdb_ai），先备份再删

用法：
    python3 scripts/unify_mysql.py            # 执行
    python3 scripts/unify_mysql.py --backup-only
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pymysql

MYSQL_HOST = os.environ.get("MYSQL_HOST", "192.168.32.128")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "123456")
RESOURCE_DB = os.environ.get("RESOURCE_DB", "aiops_resource")
AI_DB = os.environ.get("AI_DB", "cmdb_ai")

BACKUP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backup")

# aiops_resource 里历史遗留的 AI 表副本（真实数据在 cmdb_ai）
STALE_AI_TABLES = [
    "cmdb_skill", "cmdb_mcp_server", "cmdb_plugin",
    "cmdb_ai_grant", "cmdb_feishu_channel", "cmdb_feishu_grant", "cmdb_feishu_identity",
]

# 平台部门树（与 cmdb_dept 的 dept_code 一一对应）
DEPTS = [
    # dept_id, dept_code, dept_name, parent_id, sort_num
    (1, "D-RD", "研发中心", 0, 1),
    (2, "D-RD-PLAT", "平台组", 1, 2),
    (3, "D-RD-DATA", "数据组", 1, 3),
    (4, "D-TEST", "测试部", 0, 4),
    (5, "D-OPS", "运维部", 0, 5),
]

WORK_SPACE_ID = 1

# 人员绑定部门：(account, dept_id, is_main)
USER_DEPTS = [
    ("hmwang24", 2, 1),
    ("E0028517", 3, 1),
    ("depttest", 4, 1),
]

# 部门绑定角色：(dept_id, role_id)
DEPT_ROLES = [
    (1, 3),   # 研发中心 -> 管理员
    (2, 3),   # 平台组   -> 管理员
    (4, 2),   # 测试部   -> 空间管理员
]


def connect(db):
    return pymysql.connect(host=MYSQL_HOST, port=MYSQL_PORT, user=MYSQL_USER,
                           password=MYSQL_PASSWORD, database=db,
                           charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
                           autocommit=False)


def step(title):
    print("\n=== %s ===" % title)


def alter_cmdb_dept(cur):
    """补齐 cmdb_dept 缺失的列，并回填 platform_dept_id。"""
    cur.execute("SHOW COLUMNS FROM cmdb_dept")
    live = {r["Field"]: r for r in cur.fetchall()}

    if "platform_dept_id" not in live:
        cur.execute("ALTER TABLE cmdb_dept ADD COLUMN platform_dept_id BIGINT NULL "
                    "COMMENT '平台部门id（aiops_resource.sys_department）'")
        print("  + cmdb_dept.platform_dept_id")
    if "create_time" not in live:
        cur.execute("ALTER TABLE cmdb_dept ADD COLUMN create_time DATETIME NOT NULL "
                    "DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'")
        print("  + cmdb_dept.create_time")
    if "modify_time" not in live:
        cur.execute("ALTER TABLE cmdb_dept ADD COLUMN modify_time DATETIME NOT NULL "
                    "DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'")
        print("  + cmdb_dept.modify_time")

    cur.execute("SHOW INDEX FROM cmdb_dept")
    idx_names = {r["Key_name"] for r in cur.fetchall()}
    if "idx_cmdb_dept_platform_dept_id" not in idx_names:
        cur.execute("ALTER TABLE cmdb_dept ADD INDEX idx_cmdb_dept_platform_dept_id "
                    "(platform_dept_id)")
        print("  + index idx_cmdb_dept_platform_dept_id")

    # 回填：老数据 platform_dept_id 缺失时按 dept_id 对齐（两棵树同源同 id）
    cur.execute("SELECT dept_id, platform_dept_id FROM cmdb_dept")
    rows = cur.fetchall()
    for r in rows:
        if r["platform_dept_id"] is None:
            cur.execute("UPDATE cmdb_dept SET platform_dept_id = %s WHERE dept_id = %s",
                        (r["dept_id"], r["dept_id"]))
    print("  回填 platform_dept_id 完成（%d 行）" % len(rows))


def seed_departments(cur):
    for dept_id, code, name, parent, sort_num in DEPTS:
        cur.execute("SELECT dept_id FROM sys_department WHERE dept_id = %s", (dept_id,))
        if cur.fetchone():
            cur.execute("UPDATE sys_department SET work_space_id=%s, parent_id=%s, dept_name=%s, "
                        "dept_code=%s, sort_num=%s, isvalid=TRUE WHERE dept_id=%s",
                        (WORK_SPACE_ID, parent, name, code, sort_num, dept_id))
        else:
            cur.execute("INSERT INTO sys_department (dept_id, work_space_id, parent_id, dept_name, "
                        "dept_code, remark, sort_num, isvalid, create_user) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,1,1)",
                        (dept_id, WORK_SPACE_ID, parent, name, code, "CMDB 部门树同步", sort_num))
    print("  sys_department 播种 %d 个部门" % len(DEPTS))


def seed_user_departments(cur):
    cur.execute("SELECT user_id, account FROM sys_user")
    users = {r["account"]: r["user_id"] for r in cur.fetchall()}
    n = 0
    for account, dept_id, is_main in USER_DEPTS:
        uid = users.get(account)
        if uid is None:
            print("  跳过 %s：sys_user 里没有这个账号" % account)
            continue
        cur.execute("SELECT id FROM sys_user_department WHERE user_id=%s AND dept_id=%s", (uid, dept_id))
        if not cur.fetchone():
            cur.execute("INSERT INTO sys_user_department (user_id, dept_id, is_main) "
                        "VALUES (%s,%s,%s)", (uid, dept_id, is_main))
            n += 1
    print("  sys_user_department 新增 %d 条绑定" % n)


def seed_department_roles(cur):
    n = 0
    for dept_id, role_id in DEPT_ROLES:
        cur.execute("SELECT id FROM sys_department_role WHERE dept_id=%s AND role_id=%s",
                    (dept_id, role_id))
        if not cur.fetchone():
            cur.execute("INSERT INTO sys_department_role (dept_id, role_id, work_space_id) "
                        "VALUES (%s,%s,%s)", (dept_id, role_id, WORK_SPACE_ID))
            n += 1
    print("  sys_department_role 新增 %d 条绑定" % n)


def backup_stale_ai_tables(cur):
    """把 aiops_resource 里的 AI 表导出成 SQL 文件再删。"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    path = os.path.join(BACKUP_DIR, "stale_ai_tables.%s.sql" % RESOURCE_DB)
    dump = subprocess.run(
        ["mysqldump", "-h", MYSQL_HOST, "-P", str(MYSQL_PORT), "-u", MYSQL_USER,
         "-p" + MYSQL_PASSWORD, "--no-tablespaces", "--skip-add-drop-table",
         "--result-file=" + path, RESOURCE_DB] + STALE_AI_TABLES,
        capture_output=True, text=True)
    if dump.returncode != 0:
        print("  备份失败（继续，不删表）：%s" % dump.stderr.strip()[:300])
        return False
    print("  已备份到 %s" % path)
    return True


def drop_stale_ai_tables(cur):
    cur.execute("SHOW TABLES")
    live = {list(r.values())[0] for r in cur.fetchall()}
    for t in STALE_AI_TABLES:
        if t in live:
            cur.execute("DROP TABLE `%s`" % t)
            print("  - 清理残留表 %s（数据在 %s）" % (t, AI_DB))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backup-only", action="store_true", help="只备份 aiops_resource 里的残留 AI 表")
    args = ap.parse_args()

    conn = connect(RESOURCE_DB)
    cur = conn.cursor()

    if args.backup_only:
        step("备份残留 AI 表")
        backup_stale_ai_tables(cur)
        return 0

    step("1/4 补齐 cmdb_dept 结构并对齐两棵部门树")
    alter_cmdb_dept(cur)

    step("2/4 播种平台部门树 sys_department")
    seed_departments(cur)

    step("3/4 播种人员/部门绑定")
    seed_user_departments(cur)
    seed_department_roles(cur)

    conn.commit()

    step("4/4 清理 aiops_resource 里的 AI 表残留")
    backup_stale_ai_tables(cur)
    drop_stale_ai_tables(cur)
    conn.commit()

    conn.close()

    step("完成")
    print("资源库: %s@%s:%d/%s" % (MYSQL_USER, MYSQL_HOST, MYSQL_PORT, RESOURCE_DB))
    print("AI 库  : %s@%s:%d/%s" % (MYSQL_USER, MYSQL_HOST, MYSQL_PORT, AI_DB))
    return 0


if __name__ == "__main__":
    sys.exit(main())
