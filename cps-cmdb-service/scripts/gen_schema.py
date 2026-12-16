#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 cmdb_v3 的建表脚本与演示数据（Oracle / MySQL 双方言）。

两份 SQL 由同一份结构描述生成，避免两套方言漂移。

用法：
    python3 scripts/gen_schema.py
"""
import pathlib
import random

OUT = pathlib.Path(__file__).resolve().parent.parent / "sql"

# ---------------------------------------------------------------- 表结构
# (表名, 中文名, [(列名, 类型键, 长度, 是否可空, 默认值, 注释)])
TABLES = [
    ("cmdb_ci_type", "资源类型", [
        ("ci_type_id", "PK", None, "NOT NULL", None, "资源类型id"),
        ("type_code", "STR", 64, "NOT NULL", None, "类型编码"),
        ("type_name", "STR", 100, "NOT NULL", None, "类型名称"),
        ("parent_type_id", "BIGINT", None, "NULL", None, "父类型id"),
        ("icon", "STR", 100, "NULL", None, "图标"),
        ("sort_num", "INT", None, "NOT NULL", "0", "序号"),
        ("isvalid", "BOOL", None, "NOT NULL", "1", "是否有效"),
    ]),
    ("cmdb_dept", "部门", [
        ("dept_id", "PK", None, "NOT NULL", None, "部门id"),
        ("platform_dept_id", "BIGINT", None, "NULL", None, "平台部门id（aiops_resource.sys_department）"),
        ("dept_code", "STR", 64, "NULL", None, "部门编码"),
        ("dept_name", "STR", 100, "NOT NULL", None, "部门名称"),
        ("parent_id", "BIGINT", None, "NOT NULL", "0", "父部门id"),
        ("dept_path", "STR", 500, "NOT NULL", None, "部门路径"),
        ("path_name", "STR", 500, "NOT NULL", None, "部门全路径名称"),
        ("sort_num", "INT", None, "NOT NULL", "0", "序号"),
        ("isvalid", "BOOL", None, "NOT NULL", "1", "是否有效"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
        ("modify_time", "TS", None, "NOT NULL", None, "更新时间"),
    ]),
    ("cmdb_ci", "资源实例", [
        ("ci_id", "PK", None, "NOT NULL", None, "资源id"),
        ("ci_type_id", "BIGINT", None, "NOT NULL", None, "资源类型id"),
        ("ci_code", "STR", 100, "NOT NULL", None, "资源编码"),
        ("ci_name", "STR", 200, "NOT NULL", None, "资源名称"),
        ("status", "STR", 32, "NOT NULL", "'online'", "状态"),
        ("maintainer_a", "STR", 100, "NULL", None, "主岗维护人（账号）"),
        ("maintainer_b", "STR", 100, "NULL", None, "备岗维护人（账号）"),
        ("dept_id", "BIGINT", None, "NULL", None, "所属部门id"),
        ("dept_path", "STR", 500, "NULL", None, "所属部门路径（冗余）"),
        ("project_name", "STR", 100, "NULL", None, "所属项目"),
        ("ip", "STR", 64, "NULL", None, "IP"),
        ("attr_data", "JSON", None, "NULL", None, "扩展属性(JSON)"),
        ("source_system", "STR", 64, "NOT NULL", "'cmdb'", "来源系统"),
        ("source_pk", "STR", 200, "NULL", None, "来源主键"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
        ("modify_time", "TS", None, "NOT NULL", None, "更新时间"),
    ]),
    ("cmdb_rel_type", "关系类型", [
        ("rel_type_id", "PK", None, "NOT NULL", None, "关系类型id"),
        ("rel_code", "STR", 64, "NOT NULL", None, "关系编码"),
        ("rel_name", "STR", 100, "NOT NULL", None, "关系名称"),
        ("from_type_id", "BIGINT", None, "NOT NULL", None, "起点资源类型id"),
        ("to_type_id", "BIGINT", None, "NOT NULL", None, "终点资源类型id"),
        ("direction", "STR", 16, "NOT NULL", "'forward'", "方向"),
        ("sort_num", "INT", None, "NOT NULL", "0", "序号"),
    ]),
    ("cmdb_ci_rel", "资源关系实例", [
        ("id", "PK", None, "NOT NULL", None, "主键"),
        ("from_ci_id", "BIGINT", None, "NOT NULL", None, "起点资源id"),
        ("rel_type_id", "BIGINT", None, "NOT NULL", None, "关系类型id"),
        ("to_ci_id", "BIGINT", None, "NOT NULL", None, "终点资源id"),
        ("attr_data", "JSON", None, "NULL", None, "扩展属性(JSON)"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
    ]),
    ("cmdb_topo_template", "拓扑场景", [
        ("template_id", "PK", None, "NOT NULL", None, "模板id"),
        ("ci_type_id", "BIGINT", None, "NOT NULL", None, "资源类型id"),
        ("name", "STR", 100, "NOT NULL", None, "场景名称"),
        ("is_default", "BOOL", None, "NOT NULL", "0", "是否默认"),
        ("is_active", "BOOL", None, "NOT NULL", "1", "是否启用"),
        ("config", "JSON", None, "NULL", None, "展开配置(JSON)"),
    ]),
    ("cmdb_skill", "AI 技能（SKILL.md）", [
        ("skill_id", "PK", None, "NOT NULL", None, "技能id"),
        ("skill_code", "STR", 64, "NOT NULL", None, "技能编码"),
        ("name", "STR", 100, "NOT NULL", None, "技能名称"),
        ("description", "STR", 500, "NULL", None, "技能描述（何时使用）"),
        ("version", "STR", 32, "NULL", None, "版本"),
        ("source_type", "STR", 32, "NOT NULL", "'local'", "来源 local/market"),
        ("content_md", "JSON", None, "NOT NULL", None, "SKILL.md 正文"),
        ("status", "STR", 32, "NOT NULL", "'enabled'", "状态"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
        ("modify_time", "TS", None, "NOT NULL", None, "更新时间"),
    ]),
    ("cmdb_mcp_server", "MCP Server", [
        ("mcp_id", "PK", None, "NOT NULL", None, "MCP id"),
        ("mcp_code", "STR", 64, "NOT NULL", None, "MCP 编码"),
        ("name", "STR", 100, "NOT NULL", None, "名称"),
        ("transport", "STR", 32, "NOT NULL", "'streamableHttp'", "传输方式"),
        ("url", "STR", 300, "NULL", None, "HTTP 地址"),
        ("command", "STR", 200, "NULL", None, "stdio 启动命令"),
        ("args", "JSON", None, "NULL", None, "stdio 参数"),
        ("enabled_tools", "JSON", None, "NULL", None, "启用的工具名数组"),
        ("status", "STR", 32, "NOT NULL", "'enabled'", "状态"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
        ("modify_time", "TS", None, "NOT NULL", None, "更新时间"),
    ]),
    ("cmdb_plugin", "Agent 插件", [
        ("plugin_id", "PK", None, "NOT NULL", None, "插件id"),
        ("plugin_code", "STR", 64, "NOT NULL", None, "插件编码"),
        ("name", "STR", 100, "NOT NULL", None, "插件名称"),
        ("type", "STR", 32, "NOT NULL", "'agent'", "插件类型"),
        ("entry", "STR", 200, "NULL", None, "入口"),
        ("config", "JSON", None, "NULL", None, "插件配置"),
        ("status", "STR", 32, "NOT NULL", "'enabled'", "状态"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
        ("modify_time", "TS", None, "NOT NULL", None, "更新时间"),
    ]),
    ("cmdb_ai_grant", "AI 能力授权下放", [
        ("grant_id", "PK", None, "NOT NULL", None, "授权id"),
        ("subject_type", "STR", 16, "NOT NULL", None, "主体类型 dept/role/user"),
        ("subject_id", "STR", 100, "NOT NULL", None, "主体id"),
        ("target_type", "STR", 16, "NOT NULL", None, "目标类型 skill/mcp/plugin"),
        ("target_code", "STR", 64, "NOT NULL", None, "目标编码"),
        ("scope", "STR", 32, "NOT NULL", "'dept'", "数据范围 all/dept/dept_sub/self"),
        ("granted_by", "STR", 100, "NULL", None, "授权人"),
        ("granted_at", "TS", None, "NOT NULL", None, "授权时间"),
        ("expire_at", "TS", None, "NULL", None, "过期时间"),
    ]),
    ("cmdb_feishu_channel", "飞书机器人通道", [
        ("channel_id", "PK", None, "NOT NULL", None, "通道id"),
        ("channel_code", "STR", 64, "NOT NULL", None, "通道编码"),
        ("name", "STR", 100, "NOT NULL", None, "名称"),
        ("app_id", "STR", 100, "NOT NULL", None, "飞书应用id"),
        ("app_secret_ref", "STR", 200, "NULL", None, "密钥引用（不存明文）"),
        ("bot_name", "STR", 100, "NULL", None, "机器人名称"),
        ("agent_ids", "JSON", None, "NULL", None, "放开的技能编码数组"),
        ("data_scope", "STR", 32, "NOT NULL", "'self'", "默认数据范围"),
        ("reply_mode", "STR", 32, "NOT NULL", "'stream'", "回复方式"),
        ("status", "STR", 32, "NOT NULL", "'enabled'", "状态"),
        ("create_time", "TS", None, "NOT NULL", None, "创建时间"),
        ("modify_time", "TS", None, "NOT NULL", None, "更新时间"),
    ]),
    ("cmdb_feishu_grant", "飞书授权规则", [
        ("grant_id", "PK", None, "NOT NULL", None, "授权id"),
        ("channel_id", "BIGINT", None, "NOT NULL", None, "通道id"),
        ("subject_type", "STR", 16, "NOT NULL", None, "主体类型 dept/role/user"),
        ("subject_id", "STR", 100, "NOT NULL", None, "主体id"),
        ("agent_ids", "JSON", None, "NULL", None, "允许的技能编码数组"),
        ("data_scope", "STR", 32, "NOT NULL", "'dept'", "数据范围"),
        ("enabled", "BOOL", None, "NOT NULL", "1", "是否启用"),
        ("granted_by", "STR", 100, "NULL", None, "授权人"),
        ("granted_at", "TS", None, "NOT NULL", None, "授权时间"),
        ("expire_at", "TS", None, "NULL", None, "过期时间"),
    ]),
    ("cmdb_feishu_identity", "飞书身份映射", [
        ("id", "PK", None, "NOT NULL", None, "主键"),
        ("channel_id", "BIGINT", None, "NOT NULL", None, "通道id"),
        ("open_id", "STR", 128, "NOT NULL", None, "飞书 open_id（应用维度）"),
        ("feishu_user_id", "STR", 128, "NULL", None, "飞书 user_id"),
        ("union_id", "STR", 128, "NULL", None, "飞书 union_id"),
        ("account", "STR", 100, "NULL", None, "平台账号"),
        ("bound_at", "TS", None, "NOT NULL", None, "绑定时间"),
        ("last_seen_at", "TS", None, "NULL", None, "最后活跃时间"),
    ]),
]

INDEXES = [
    ("cmdb_ci_type", ["type_code"], True),
    ("cmdb_dept", ["dept_path"], False),
    ("cmdb_dept", ["platform_dept_id"], False),
    ("cmdb_dept", ["parent_id"], False),
    ("cmdb_ci", ["ci_type_id"], False),
    ("cmdb_ci", ["maintainer_a"], False),
    ("cmdb_ci", ["maintainer_b"], False),
    ("cmdb_ci", ["dept_path"], False),
    ("cmdb_ci", ["source_system", "source_pk"], True),
    ("cmdb_rel_type", ["rel_code"], True),
    ("cmdb_ci_rel", ["from_ci_id"], False),
    ("cmdb_ci_rel", ["to_ci_id"], False),
    ("cmdb_ci_rel", ["from_ci_id", "rel_type_id", "to_ci_id"], True),
    ("cmdb_topo_template", ["ci_type_id"], False),
    ("cmdb_skill", ["skill_code"], True),
    ("cmdb_mcp_server", ["mcp_code"], True),
    ("cmdb_plugin", ["plugin_code"], True),
    ("cmdb_ai_grant", ["subject_type", "subject_id", "target_type", "target_code"], True),
    ("cmdb_feishu_channel", ["channel_code"], True),
    ("cmdb_feishu_grant", ["channel_id", "subject_type", "subject_id"], True),
    ("cmdb_feishu_identity", ["channel_id", "open_id"], True),
]


def col_type(kind, length, dialect):
    if dialect == "oracle":
        if kind == "STR":
            return "VARCHAR2(%d)" % length
        return {
            "PK": "NUMBER(19) GENERATED BY DEFAULT AS IDENTITY",
            "BIGINT": "NUMBER(19)",
            "INT": "NUMBER(10)",
            "BOOL": "NUMBER(1)",
            "TS": "TIMESTAMP(0)",
            "JSON": "CLOB",
        }[kind]
    if kind == "STR":
        return "varchar(%d)" % length
    return {
        "PK": "bigint(20) NOT NULL AUTO_INCREMENT",
        "BIGINT": "bigint(20)",
        "INT": "int(11)",
        "BOOL": "tinyint(1)",
        "TS": "datetime",
        "JSON": "longtext",
    }[kind]


def ddl(dialect):
    lines = []
    title = "Oracle" if dialect == "oracle" else "MySQL"
    lines.append("-- =====================================================================")
    lines.append("-- CMDB 资源库（cmdb_* 表）建表脚本 —— %s" % title)
    lines.append("-- 由 scripts/gen_schema.py 生成，Oracle / MySQL 结构保持一致")
    lines.append("-- =====================================================================")
    lines.append("")
    for table, cn, cols in TABLES:
        lines.append("-- %s（%s）" % (table, cn))
        if dialect == "oracle":
            lines.append("CREATE TABLE %s (" % table)
            parts = []
            for name, kind, length, nullable, default, comment in cols:
                t = col_type(kind, length, dialect)
                if kind == "PK":
                    parts.append('  %s %s PRIMARY KEY' % (name, t))
                else:
                    seg = "  %s %s" % (name, t)
                    if default is not None:
                        seg += " DEFAULT %s" % default
                    seg += " NOT NULL" if nullable == "NOT NULL" else ""
                    parts.append(seg)
            lines.append(",\n".join(parts))
            lines.append(");")
            for name, kind, length, nullable, default, comment in cols:
                lines.append("COMMENT ON COLUMN %s.%s IS '%s';" % (table, name, comment))
            lines.append("COMMENT ON TABLE %s IS '%s';" % (table, cn))
        else:
            lines.append("CREATE TABLE IF NOT EXISTS `%s` (" % table)
            parts = []
            for name, kind, length, nullable, default, comment in cols:
                t = col_type(kind, length, dialect)
                seg = "  `%s` %s" % (name, t)
                if default is not None:
                    seg += " DEFAULT %s" % default
                if nullable == "NOT NULL":
                    # PK 列的类型串里已经带了 NOT NULL AUTO_INCREMENT，别再追加一次
                    if kind != "PK":
                        seg += " NOT NULL"
                seg += " COMMENT '%s'" % comment
                parts.append(seg)
            if dialect == "mysql":
                # 主键单独一行；join 时已经会加分隔逗号，这里不要再手动加
                parts.append("  PRIMARY KEY (`%s`)" % cols[0][0])
            lines.append(",\n".join(parts))
            lines.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='%s';" % cn)
        lines.append("")

    lines.append("-- 索引")
    for table, cols, uniq in INDEXES:
        idx = "idx_%s_%s" % (table, "_".join(c.replace("_", "") for c in cols)[:30])
        if uniq:
            idx = "uk_%s_%s" % (table, "_".join(c.replace("_", "") for c in cols)[:30])
        collist = ", ".join(("`%s`" % c) if dialect == "mysql" else c for c in cols)
        kind = "UNIQUE INDEX" if uniq else "INDEX"
        if dialect == "oracle":
            lines.append("CREATE %s %s ON %s (%s);" % (kind, idx, table, collist))
        else:
            lines.append("CREATE %s %s ON `%s` (%s);" % (kind, idx, table, collist))
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- 演示数据
DEPTS = [
    # (id, code, name, parent, path, path_name)
    (1, "D-RD", "研发中心", 0, "研发中心", "研发中心"),
    (2, "D-RD-PLAT", "平台组", 1, "研发中心/平台组", "研发中心/平台组"),
    (3, "D-RD-DATA", "数据组", 1, "研发中心/数据组", "研发中心/数据组"),
    (4, "D-TEST", "测试部", 0, "测试部", "测试部"),
    (5, "D-OPS", "运维部", 0, "运维部", "运维部"),
]

CI_TYPES = [
    (1, "APP", "应用系统", None, "icon-yingyong", 1),
    (2, "DB", "数据库", None, "icon-shujuku", 2),
    (3, "MIDDLE", "中间件", None, "icon-zhongjianjian", 3),
    (4, "VM", "虚拟机", None, "icon-xuniji", 4),
    (5, "PHYSICAL", "物理机", None, "icon-wuliji", 5),
    (6, "LB", "负载均衡", None, "icon-fuzai", 6),
]

REL_TYPES = [
    (1, "APP_DB", "应用-数据库", 1, 2),
    (2, "APP_MIDDLE", "应用-中间件", 1, 3),
    (3, "MIDDLE_VM", "中间件-虚拟机", 3, 4),
    (4, "DB_VM", "数据库-虚拟机", 2, 4),
    (5, "VM_PHYSICAL", "虚拟机-物理机", 4, 5),
    (6, "APP_LB", "应用-负载均衡", 1, 6),
]

# 维护人账号：取自 auth-all.sys_user.account，保证"个人资源大盘"能对上真实登录人
PEOPLE = ["admin", "space", "hmwang24", "E0028517", "test-log"]

APPS = [
    ("APP-ORDER", "订单中心", 2, "admin", "hmwang24", "商城"),
    ("APP-PAY", "支付网关", 2, "hmwang24", "E0028517", "商城"),
    ("APP-USER", "用户中心", 3, "E0028517", "admin", "基础平台"),
    ("APP-REPORT", "报表平台", 3, "admin", "space", "基础平台"),
    ("APP-LOGS", "日志检索", 3, "space", "test-log", "基础平台"),
    ("APP-MON", "监控告警", 5, "test-log", "admin", "运维"),
    ("APP-CRM", "客户管理", 4, "test-log", "hmwang24", "内部系统"),
    ("APP-WMS", "仓储管理", 4, "space", "E0028517", "内部系统"),
]

MIDS = ["Redis", "Kafka", "Nginx", "Tomcat", "RabbitMQ", "Elasticsearch"]
DBS = ["MySQL", "Oracle", "PostgreSQL", "TiDB", "MongoDB"]


def build_cis():
    """生成资源实例 + 关系。返回 (cis, rels)"""
    random.seed(20251213)
    cis, rels = [], []
    ci_id = 0

    def add(type_id, code, name, maint_a, maint_b, dept, path, project, ip=None, attr=None):
        nonlocal ci_id
        ci_id += 1
        cis.append({
            "ci_id": ci_id, "ci_type_id": type_id, "ci_code": code, "ci_name": name,
            "status": "online" if random.random() > 0.12 else "offline",
            "maintainer_a": maint_a, "maintainer_b": maint_b,
            "dept_id": dept, "dept_path": path, "project_name": project, "ip": ip,
            "attr_data": attr or {},
        })
        return ci_id

    # 物理机
    phys = []
    for i in range(1, 13):
        dept = random.choice([2, 3, 4, 5])
        path = next(d[4] for d in DEPTS if d[0] == dept)
        pid = add(5, "PHY-%03d" % i, "宿主机-phy-%03d" % i,
                  random.choice(PEOPLE), random.choice(PEOPLE), dept, path,
                  random.choice(["商城", "基础平台", "运维"]), "172.20.%d.%d" % (dept, i),
                  {"cpu": random.choice(["32C", "64C", "16C"]), "mem": "256G",
                   "idc": random.choice(["A栋3层", "B栋2层"]), "sn": "SN%06d" % i})
        phys.append(pid)

    # 虚拟机
    vms = []
    for i in range(1, 25):
        dept = random.choice([2, 3, 4, 5])
        path = next(d[4] for d in DEPTS if d[0] == dept)
        vid = add(4, "VM-%03d" % i, "虚拟机-vm-%03d" % i,
                  random.choice(PEOPLE), random.choice(PEOPLE), dept, path,
                  random.choice(["商城", "基础平台", "运维", "内部系统"]),
                  "10.20.%d.%d" % (dept, i),
                  {"vcpu": random.choice([4, 8, 16]), "mem": random.choice(["8G", "16G", "32G"]),
                   "os": random.choice(["CentOS 7.9", "Kylin V10", "Ubuntu 22.04"])})
        vms.append(vid)
        # 虚拟机 -> 物理机
        rels.append((vid, 5, random.choice(phys)))

    # 中间件
    mids = []
    for i in range(1, 13):
        dept = random.choice([2, 3, 5])
        path = next(d[4] for d in DEPTS if d[0] == dept)
        mid = add(3, "MID-%03d" % i, "%s-%02d" % (random.choice(MIDS), i),
                  random.choice(PEOPLE), random.choice(PEOPLE), dept, path,
                  random.choice(["商城", "基础平台", "运维"]),
                  "10.30.%d.%d" % (dept, i),
                  {"port": random.choice([6379, 9092, 8080, 5672, 9200]),
                   "version": random.choice(["7.0", "3.6", "1.24"])})
        mids.append(mid)
        for _ in range(random.randint(1, 2)):
            rels.append((mid, 3, random.choice(vms)))

    # 数据库
    dbs = []
    for i in range(1, 9):
        dept = random.choice([2, 3, 4])
        path = next(d[4] for d in DEPTS if d[0] == dept)
        dbid = add(2, "DB-%03d" % i, "%s实例-%02d" % (random.choice(DBS), i),
                   random.choice(PEOPLE), random.choice(PEOPLE), dept, path,
                   random.choice(["商城", "基础平台", "内部系统"]),
                   "10.40.%d.%d" % (dept, i),
                   {"engine": random.choice(DBS), "size": random.choice(["512G", "1T", "2T"]),
                    "ha": random.random() > 0.5})
        dbs.append(dbid)
        for _ in range(random.randint(1, 2)):
            rels.append((dbid, 4, random.choice(vms)))

    # 负载均衡
    lbs = []
    for i in range(1, 4):
        dept = random.choice([2, 5])
        path = next(d[4] for d in DEPTS if d[0] == dept)
        lbs.append(add(6, "LB-%03d" % i, "负载均衡-lb-%02d" % i,
                       random.choice(PEOPLE), random.choice(PEOPLE), dept, path,
                       random.choice(["商城", "运维"]), "10.50.%d.%d" % (dept, i),
                       {"vip": "172.30.0.%d" % (10 + i), "bandwidth": "100M"}))

    # 应用系统
    app_ids = []
    for code, name, dept, ma, mb, proj in APPS:
        path = next(d[4] for d in DEPTS if d[0] == dept)
        aid = add(1, code, name, ma, mb, dept, path, proj,
                  None, {"owner": ma, "backup": mb, "level": random.choice(["P0", "P1", "P2"]),
                         "online_date": "2025-%02d-%02d" % (random.randint(1, 12), random.randint(1, 28))})
        app_ids.append(aid)
        for _ in range(random.randint(1, 2)):
            rels.append((aid, 1, random.choice(dbs)))
        for _ in range(random.randint(1, 2)):
            rels.append((aid, 2, random.choice(mids)))
        if random.random() > 0.5:
            rels.append((aid, 6, random.choice(lbs)))

    # 关系表上有 (from_ci_id, rel_type_id, to_ci_id) 唯一约束，这里去重
    seen = set()
    deduped = []
    for r in rels:
        if r in seen:
            continue
        seen.add(r)
        deduped.append(r)

    return cis, deduped


def seed(dialect):
    cis, rels = build_cis()
    lines = []
    title = "Oracle" if dialect == "oracle" else "MySQL"
    lines.append("-- =====================================================================")
    lines.append("-- CMDB 演示数据 —— %s" % title)
    lines.append("-- 部门 / 资源类型 / 关系类型 / 拓扑场景 / 资源实例 / 资源关系")
    lines.append("-- 维护人账号取自 auth-all.sys_user.account，可直接登录验证个人大盘")
    lines.append("-- =====================================================================")
    lines.append("")

    def q(v):
        if v is None:
            return "NULL"
        if isinstance(v, bool):
            return "1" if v else "0"
        if isinstance(v, int):
            return str(v)
        s = str(v).replace("'", "''")
        return "'%s'" % s

    lines.append("-- 部门")
    for did, code, name, parent, path, pname in DEPTS:
        lines.append(
            "INSERT INTO cmdb_dept (dept_id, dept_code, dept_name, parent_id, dept_path, path_name, sort_num, isvalid) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 1);"
            % (q(did), q(code), q(name), q(parent), q(path), q(pname), q(did)))

    lines.append("")
    lines.append("-- 资源类型")
    for tid, code, name, parent, icon, sort in CI_TYPES:
        lines.append(
            "INSERT INTO cmdb_ci_type (ci_type_id, type_code, type_name, parent_type_id, icon, sort_num, isvalid) "
            "VALUES (%s, %s, %s, %s, %s, %s, 1);"
            % (q(tid), q(code), q(name), q(parent), q(icon), q(sort)))

    lines.append("")
    lines.append("-- 关系类型")
    for rid, code, name, ft, tt in REL_TYPES:
        lines.append(
            "INSERT INTO cmdb_rel_type (rel_type_id, rel_code, rel_name, from_type_id, to_type_id, direction, sort_num) "
            "VALUES (%s, %s, %s, %s, %s, 'forward', %s);"
            % (q(rid), q(code), q(name), q(ft), q(tt), q(rid)))

    lines.append("")
    lines.append("-- 拓扑场景")
    topo = [
        (1, 1, "应用系统全链路拓扑", 1,
         '{"layers":[{"rel_type_ids":[1,2,6],"depth":1},{"rel_type_ids":[3,4],"depth":2},{"rel_type_ids":[5],"depth":3}],"max_nodes":80}'),
        (2, 5, "物理机承载拓扑", 1, '{"layers":[{"rel_type_ids":[5],"depth":1}],"max_nodes":60}'),
        (3, 1, "应用直连拓扑", 0, '{"layers":[{"rel_type_ids":[1,2],"depth":1}],"max_nodes":40}'),
    ]
    for tid, type_id, name, is_def, cfg in topo:
        lines.append(
            "INSERT INTO cmdb_topo_template (template_id, ci_type_id, name, is_default, is_active, config) "
            "VALUES (%s, %s, %s, %s, 1, %s);" % (q(tid), q(type_id), q(name), q(is_def), q(cfg)))

    lines.append("")
    lines.append("-- 资源实例")
    for c in cis:
        lines.append(
            "INSERT INTO cmdb_ci (ci_type_id, ci_code, ci_name, status, maintainer_a, maintainer_b, dept_id, dept_path, "
            "project_name, ip, attr_data, source_system, source_pk, create_time, modify_time) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'cmdb', %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);"
            % (q(c["ci_type_id"]), q(c["ci_code"]), q(c["ci_name"]), q(c["status"]),
               q(c["maintainer_a"]), q(c["maintainer_b"]), q(c["dept_id"]), q(c["dept_path"]),
               q(c["project_name"]), q(c["ip"]), q(c["attr_data"] and __import__("json").dumps(c["attr_data"], ensure_ascii=False)),
               q(c["ci_code"])))

    lines.append("")
    lines.append("-- 资源关系（拓扑边）")
    for from_ci, rel_type, to_ci in rels:
        lines.append(
            "INSERT INTO cmdb_ci_rel (from_ci_id, rel_type_id, to_ci_id, create_time) "
            "VALUES (%s, %s, %s, CURRENT_TIMESTAMP);" % (q(from_ci), q(rel_type), q(to_ci)))

    lines.append("")
    lines.append("COMMIT;")
    lines.append("")
    return "\n".join(lines)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for dialect, fname in (("oracle", "cmdb_schema.oracle.sql"), ("mysql", "cmdb_schema.mysql.sql")):
        (OUT / fname).write_text(ddl(dialect) + "\n" + seed(dialect), encoding="utf-8")
        print("generated", OUT / fname)
    cis, rels = build_cis()
    print("资源实例 %d 条，资源关系 %d 条" % (len(cis), len(rels)))


if __name__ == "__main__":
    main()
