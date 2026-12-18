# -*- coding: utf-8 -*-
"""初始化统一数据湖（StarRocks / MySQL 协议）的 CMDB 资源域表结构与本地假数据。

生产上资源域查的是 StarRocks（统一数据湖），本地没有 StarRocks，
就用 MySQL 复用 —— StarRocks 兼容 MySQL 协议，本地表结构与它一致。

数据模型（按需求）：
  - **所有资源一张表** ci_resource（类型直接用 type_code，不再有 ci_type_id 外键）
  - **拓扑关联关系一张表** ci_relation（from_ci_id → to_ci_id + rel_code）

另外两张是字典/维表：
  - ci_type   资源类型字典
  - ci_dept   部门树（**dept_id / dept_path 与平台 RBAC 的 auth_department 保持一致**，
                否则按部门的数据范围过滤会失效）

用法：
    python3 scripts/seed_cmdb_lake.py                 # 建库建表 + 灌假数据
    python3 scripts/seed_cmdb_lake.py --drop          # 先删表再建
    LAKE_HOST=... LAKE_PORT=... LAKE_USER=... LAKE_PASSWORD=... \
    LAKE_DB=cmdb_lake python3 scripts/seed_cmdb_lake.py
"""
import argparse
import os
import sys

try:
    import pymysql
except ImportError:
    print("需要 pymysql：pip install pymysql", file=sys.stderr)
    raise

HOST = os.environ.get("LAKE_HOST", "192.168.32.128")
PORT = int(os.environ.get("LAKE_PORT", "3306"))
USER = os.environ.get("LAKE_USER", "root")
PASSWORD = os.environ.get("LAKE_PASSWORD", "123456")
DB_NAME = os.environ.get("LAKE_DB", "cmdb_lake")

# ---------------------------------------------------------------- 表结构
# MySQL 语法；生产 StarRocks 侧改成 PRIMARY KEY 表，列定义可以照抄：
#   ... ) ENGINE=OLAP PRIMARY KEY(ci_id)
#   DISTRIBUTED BY HASH(ci_id) BUCKETS 10
#   PROPERTIES("replication_num" = "3");
DDL = [
    """
CREATE TABLE IF NOT EXISTS ci_type (
  type_code  VARCHAR(64)  NOT NULL COMMENT '类型编码 APP/DB/MIDDLE/VM/PHYSICAL/LB',
  type_name  VARCHAR(128) NOT NULL COMMENT '类型名称',
  icon       VARCHAR(64)  DEFAULT '' COMMENT '前端图标',
  sort_num   INT          DEFAULT 0,
  PRIMARY KEY (type_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资源类型字典'
""",
    """
CREATE TABLE IF NOT EXISTS ci_dept (
  dept_id    BIGINT       NOT NULL COMMENT '与平台 auth_department.dept_id 一致',
  dept_code  VARCHAR(64)  DEFAULT '',
  dept_name  VARCHAR(128) NOT NULL,
  parent_id  BIGINT       DEFAULT 0,
  dept_path  VARCHAR(512) DEFAULT '' COMMENT '形如 研发中心/平台组',
  path_name  VARCHAR(512) DEFAULT '',
  sort_num   INT          DEFAULT 0,
  PRIMARY KEY (dept_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='部门树（与平台 RBAC 对齐）'
""",
    """
CREATE TABLE IF NOT EXISTS ci_resource (
  ci_id         BIGINT       NOT NULL COMMENT '资源主键',
  type_code     VARCHAR(64)  NOT NULL COMMENT '资源类型',
  ci_code       VARCHAR(128) NOT NULL COMMENT '资源编码',
  ci_name       VARCHAR(255) NOT NULL COMMENT '资源名称',
  status        VARCHAR(32)  DEFAULT 'online',
  maintainer_a  VARCHAR(64)  DEFAULT '' COMMENT '主岗',
  maintainer_b  VARCHAR(64)  DEFAULT '' COMMENT '备岗',
  dept_id       BIGINT       DEFAULT 0,
  dept_path     VARCHAR(512) DEFAULT '',
  project_name  VARCHAR(128) DEFAULT '',
  ip            VARCHAR(64)  DEFAULT '',
  attr_data     TEXT         COMMENT '扩展属性 JSON',
  source_system VARCHAR(64)  DEFAULT 'cmdb',
  source_pk     VARCHAR(128) DEFAULT '',
  create_time   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  modify_time   DATETIME     DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (ci_id),
  KEY idx_ci_resource_type (type_code),
  KEY idx_ci_resource_dept (dept_path),
  KEY idx_ci_resource_maint_a (maintainer_a),
  KEY idx_ci_resource_maint_b (maintainer_b)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='所有资源（统一数据湖资源表）'
""",
    """
CREATE TABLE IF NOT EXISTS ci_relation (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  from_ci_id  BIGINT      NOT NULL,
  to_ci_id    BIGINT      NOT NULL,
  rel_code    VARCHAR(64) NOT NULL COMMENT '关系编码 APP_DB/APP_MIDDLE/DB_VM/VM_PHYSICAL ...',
  rel_name    VARCHAR(128) DEFAULT '' COMMENT '关系名称',
  attr_data   TEXT,
  create_time DATETIME    DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_ci_relation (from_ci_id, to_ci_id, rel_code),
  KEY idx_ci_relation_from (from_ci_id),
  KEY idx_ci_relation_to (to_ci_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='拓扑关联关系（统一数据湖关系表）'
""",
]

# 部门树：与平台 RBAC 的 auth_department 对齐（dept_id / dept_path 必须一致）
DEPTS = [
    # (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num)
    (1, "D-RD", "研发中心", 0, "研发中心", "研发中心", 1),
    (2, "D-RD-PLAT", "平台组", 1, "研发中心/平台组", "研发中心/平台组", 2),
    (3, "D-RD-DATA", "数据组", 1, "研发中心/数据组", "研发中心/数据组", 3),
    (4, "D-TEST", "测试部", 0, "测试部", "测试部", 4),
    (5, "D-OPS", "运维部", 0, "运维部", "运维部", 5),
]

TYPES = [
    ("APP", "应用系统", "icon-yingyong", 1),
    ("DB", "数据库", "icon-shujuku", 2),
    ("MIDDLE", "中间件", "icon-zhongjianjian", 3),
    ("VM", "虚拟机", "icon-xuniji", 4),
    ("PHYSICAL", "物理机", "icon-wuliji", 5),
    ("LB", "负载均衡", "icon-fuzai", 6),
]

# 假数据：3 个应用，各自挂 数据库 / 中间件 / 负载均衡 → 虚拟机 → 物理机
# (type_code, code, name, ip, dept_id, maintainer_a, maintainer_b, project)
APPS = [
    ("APP", "APP-ORDER", "订单中心", "", 2, "admin", "hmwang24", "交易域"),
    ("APP", "APP-USER", "用户中心", "", 2, "E0028517", "admin", "交易域"),
    ("APP", "APP-DATA", "数据平台", "", 3, "admin", "space", "数据域"),
]

MIDDLE_NAMES = [("MQ-KAFKA", "消息中间件-Kafka"), ("REDIS", "缓存中间件-Redis")]
DB_NAMES = [("MYSQL-ORDER", "MySQL-订单库"), ("MYSQL-USER", "MySQL-用户库"),
            ("MYSQL-DATA", "MySQL-数据仓库"), ("PG-REPORT", "PG-报表库")]
LB_NAMES = [("LB-ORDER", "负载均衡-订单"), ("LB-USER", "负载均衡-用户"), ("LB-DATA", "负载均衡-数据")]
VM_NAMES = [("VM-APP-01", "应用虚拟机-01"), ("VM-APP-02", "应用虚拟机-02"),
            ("VM-DB-01", "数据库虚拟机-01"), ("VM-DB-02", "数据库虚拟机-02"),
            ("VM-MID-01", "中间件虚拟机-01"), ("VM-MID-02", "中间件虚拟机-02"),
            ("VM-LB-01", "负载均衡虚拟机-01"), ("VM-LB-02", "负载均衡虚拟机-02")]
PHY_NAMES = [("PHY-01", "物理机-01"), ("PHY-02", "物理机-02"), ("PHY-03", "物理机-03"),
             ("PHY-04", "物理机-04"), ("PHY-05", "物理机-05"), ("PHY-06", "物理机-06"),
             ("PHY-07", "物理机-07"), ("PHY-08", "物理机-08"), ("PHY-09", "物理机-09"),
             ("PHY-10", "物理机-10"), ("PHY-11", "物理机-11"), ("PHY-12", "物理机-12")]


def build_resources():
    """生成资源与关系（本地假数据）。"""
    resources, relations = [], []
    dept_path = {1: "研发中心", 2: "研发中心/平台组", 3: "研发中心/数据组",
                 4: "测试部", 5: "运维部"}
    cid = 1000

    def add(type_code, code, name, ip, dept_id, maint_a, maint_b, project):
        nonlocal cid
        cid += 1
        resources.append({
            "ci_id": cid, "type_code": type_code, "ci_code": code, "ci_name": name,
            "status": "online", "maintainer_a": maint_a, "maintainer_b": maint_b,
            "dept_id": dept_id, "dept_path": dept_path.get(dept_id, ""),
            "project_name": project, "ip": ip,
            "attr_data": '{"source":"fake-lake"}',
            "source_system": "cmdb-lake", "source_pk": code,
        })
        return cid

    def rel(frm, to, code, name):
        relations.append({"from_ci_id": frm, "to_ci_id": to, "rel_code": code, "rel_name": name})

    # 物理机 / 虚拟机先建，关系后面连
    phy_ids = []
    for i, (code, name) in enumerate(PHY_NAMES):
        phy_ids.append(add("PHYSICAL", code, name, "172.30.1.%d" % (i + 1),
                           5, "hmwang24", "space", "基础设施"))

    vm_ids = []
    for i, (code, name) in enumerate(VM_NAMES):
        vm_ids.append(add("VM", code, name, "172.30.2.%d" % (i + 1),
                           5, "admin", "hmwang24", "基础设施"))
    for i, vid in enumerate(vm_ids):
        rel(vid, phy_ids[i % len(phy_ids)], "VM_PHYSICAL", "运行于")

    app_ids = []
    for type_code, code, name, ip, dept_id, ma, mb, project in APPS:
        app_ids.append((add("APP", code, name, ip, dept_id, ma, mb, project), code))

    db_ids, middle_ids, lb_ids = [], [], []
    for i, (code, name) in enumerate(DB_NAMES):
        db_ids.append(add("DB", code, name, "172.30.3.%d" % (i + 1),
                           3, "admin", "E0028517", "数据域"))
    for i, (code, name) in enumerate(MIDDLE_NAMES):
        middle_ids.append(add("MIDDLE", code, name, "172.30.4.%d" % (i + 1),
                               2, "hmwang24", "admin", "平台域"))
    for i, (code, name) in enumerate(LB_NAMES):
        lb_ids.append(add("LB", code, name, "172.30.5.%d" % (i + 1),
                           2, "admin", "hmwang24", "平台域"))

    # 应用 → 数据库 / 中间件 / 负载均衡 → 虚拟机
    for idx, (app_id, app_code) in enumerate(app_ids):
        rel(app_id, db_ids[idx], "APP_DB", "访问数据库")
        if idx + 1 < len(db_ids):
            rel(app_id, db_ids[idx + 1], "APP_DB", "访问数据库")
        rel(app_id, middle_ids[idx % len(middle_ids)], "APP_MIDDLE", "使用中间件")
        rel(app_id, lb_ids[idx % len(lb_ids)], "APP_LB", "接入负载均衡")

    for i, did in enumerate(db_ids):
        rel(did, vm_ids[i % len(vm_ids)], "DB_VM", "部署于")
    for i, mid in enumerate(middle_ids):
        rel(mid, vm_ids[(i + 3) % len(vm_ids)], "MIDDLE_VM", "部署于")
    for i, lb in enumerate(lb_ids):
        rel(lb, vm_ids[(i + 6) % len(vm_ids)], "LB_VM", "部署于")

    return resources, relations


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--drop", action="store_true", help="先删表再建")
    args = parser.parse_args()

    conn = pymysql.connect(host=HOST, port=PORT, user=USER, password=PASSWORD,
                           charset="utf8mb4", autocommit=True)
    with conn.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS `%s` DEFAULT CHARACTER SET utf8mb4" % DB_NAME)
    conn.close()

    conn = pymysql.connect(host=HOST, port=PORT, user=USER, password=PASSWORD,
                           database=DB_NAME, charset="utf8mb4", autocommit=True)
    with conn.cursor() as cur:
        if args.drop:
            for t in ("ci_relation", "ci_resource", "ci_dept", "ci_type"):
                cur.execute("DROP TABLE IF EXISTS `%s`" % t)
        for ddl in DDL:
            cur.execute(ddl)

        cur.execute("DELETE FROM ci_type")
        cur.executemany(
            "INSERT INTO ci_type (type_code, type_name, icon, sort_num) VALUES (%s,%s,%s,%s)", TYPES)
        cur.execute("DELETE FROM ci_dept")
        cur.executemany(
            "INSERT INTO ci_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s)", DEPTS)

        resources, relations = build_resources()
        cur.execute("DELETE FROM ci_resource")
        cur.executemany(
            "INSERT INTO ci_resource (ci_id, type_code, ci_code, ci_name, status, maintainer_a,"
            " maintainer_b, dept_id, dept_path, project_name, ip, attr_data, source_system, source_pk)"
            " VALUES (%(ci_id)s,%(type_code)s,%(ci_code)s,%(ci_name)s,%(status)s,%(maintainer_a)s,"
            "%(maintainer_b)s,%(dept_id)s,%(dept_path)s,%(project_name)s,%(ip)s,%(attr_data)s,"
            "%(source_system)s,%(source_pk)s)", resources)
        cur.execute("DELETE FROM ci_relation")
        cur.executemany(
            "INSERT INTO ci_relation (from_ci_id, to_ci_id, rel_code, rel_name)"
            " VALUES (%(from_ci_id)s,%(to_ci_id)s,%(rel_code)s,%(rel_name)s)", relations)

        cur.execute("SELECT COUNT(*) FROM ci_resource")
        n_res = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM ci_relation")
        n_rel = cur.fetchone()[0]
    conn.close()

    print("数据湖 %s@%s:%s/%s 就绪：资源 %d 条，关系 %d 条" % (USER, HOST, PORT, DB_NAME, n_res, n_rel))


if __name__ == "__main__":
    main()
