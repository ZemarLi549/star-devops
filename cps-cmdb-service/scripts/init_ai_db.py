#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""初始化 AI 能力库（MySQL cmdb_ai）。

AI 能力层放 MySQL，用 AgentScope 自带的 AsyncSQLAlchemyStorage 存框架实体
（agents / sessions / messages / mcps / skills / credentials ...），
我们自己管的 5 张表也放同一个库：

    cmdb_skill        技能（SKILL.md）
    cmdb_mcp_server   MCP Server 注册
    cmdb_plugin       Agent 插件（= 可授权的工具）
    cmdb_ai_grant     授权下放
    cmdb_feishu_*     飞书通道 / 授权 / 身份映射

CMDB **资源库**（cmdb_ci / cmdb_ci_rel / cmdb_dept ...）仍留在 Oracle。

用法：
    python3 scripts/init_ai_db.py            # 建表
    python3 scripts/init_ai_db.py --migrate  # 建表 + 从 Oracle 迁移存量数据
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     "scripts"))

import importlib.util

from cmdb import config as cfg
from cmdb import repository as repo

# 复用 gen_schema.py 里的表定义，保证两边结构一致
_spec = importlib.util.spec_from_file_location(
    "gen_schema", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "scripts", "gen_schema.py"))
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

# 只属于 AI 层的表
AI_TABLES = [t for t in gen.TABLES if t[0].startswith(("cmdb_skill", "cmdb_mcp", "cmdb_plugin",
                                                      "cmdb_ai_", "cmdb_feishu_"))]


def mysql_ddl():
    """生成 MySQL 建表语句（复用 gen_schema 的列定义）。"""
    out = []
    for table, cn, cols in AI_TABLES:
        parts = []
        for name, kind, length, nullable, default, comment in cols:
            t = gen.col_type(kind, length, "mysql")
            seg = "  `%s` %s" % (name, t)
            if default is not None:
                seg += " DEFAULT %s" % default
            if nullable == "NOT NULL" and kind != "PK":
                seg += " NOT NULL"
            seg += " COMMENT '%s'" % comment
            parts.append(seg)
        parts.append("  PRIMARY KEY (`%s`)" % cols[0][0])
        out.append("CREATE TABLE IF NOT EXISTS `%s` (\n%s\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='%s';"
                   % (table, ",\n".join(parts), cn))
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--migrate", action="store_true", help="从 Oracle 迁移存量数据")
    args = parser.parse_args()

    conf = cfg.get_config()
    ai_ds = conf.get("ai-datasource") or conf.get("datasource")
    print("AI 库:", ai_ds.get("database"), "@", ai_ds.get("host"))

    # 1) 框架表（AgentScope AsyncSQLAlchemyStorage）
    import asyncio

    from agentscope.app.storage import AsyncSQLAlchemyStorage

    async def init_framework_tables():
        url = ("mysql+aiomysql://%s:%s@%s:%s/%s" % (
            ai_ds["username"], ai_ds["password"], ai_ds["host"], ai_ds["port"], ai_ds["database"]))
        storage = AsyncSQLAlchemyStorage(url, create_tables=True, auto_migrate=False)
        async with storage:
            pass

    asyncio.run(init_framework_tables())
    print("  AgentScope 框架表就绪")

    # 2) 我们自己的 AI 表
    import pymysql
    conn = pymysql.connect(host=ai_ds["host"], port=int(ai_ds["port"]),
                           user=ai_ds["username"], password=ai_ds["password"],
                           database=ai_ds["database"], charset="utf8mb4")
    with conn.cursor() as cur:
        for stmt in mysql_ddl().split(";\n"):
            if stmt.strip():
                cur.execute(stmt)
    conn.commit()
    conn.close()
    print("  自研 AI 表就绪: %s" % ", ".join(t[0] for t in AI_TABLES))

    # 3) 可选：从 Oracle 迁移存量
    if args.migrate:
        oc = repo.get_conn(conf)
        ai = repo.get_ai_conn(conf) if hasattr(repo, "get_ai_conn") else None
        if ai is None:
            print("  跳过迁移：repository 还没有 get_ai_conn")
            return 1
        moved = 0
        ai_cur = ai.cursor()
        for table, _cn, cols in AI_TABLES:
            names = [c[0] for c in cols]
            src = repo._rows(oc, "SELECT %s FROM %s" % (", ".join(names), table))
            for r in src:
                marks = ", ".join("%s" for _ in names)
                ai_cur.execute("INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(names), marks),
                               tuple(r.get(n) for n in names))
            ai.commit()
            moved += len(src)
        print("  已迁移 %d 行" % moved)
    return 0


if __name__ == "__main__":
    sys.exit(main())
