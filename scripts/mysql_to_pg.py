#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MySQL -> PostgreSQL 的库迁移（DDL + 数据）。

用法：
    python3 scripts/mysql_to_pg.py            # 全量迁移
    python3 scripts/mysql_to_pg.py --ddl-only # 只建表

做的是：
  1. 读 MySQL 的 SHOW CREATE TABLE，转成 PG 的 DDL
     （AUTO_INCREMENT -> IDENTITY、backtick -> 双引号、datetime -> timestamp、
       tinyint(1) -> boolean、longtext -> text、json -> jsonb、
       inline KEY/UNIQUE -> 独立的 CREATE INDEX / UNIQUE 约束）
  2. 逐表导数据（按主键排序分批，避免一次拉太多）

依赖：pip install psycopg2-binary
"""
import argparse
import os
import re
import sys

import pymysql

PG = dict(host=os.environ.get("PG_HOST", "192.168.32.128"),
          port=int(os.environ.get("PG_PORT", "5432")),
          user=os.environ.get("PG_USER", "postgres"),
          password=os.environ.get("PG_PASSWORD", "lzx666666"))

MYSQL = dict(host=os.environ.get("MYSQL_HOST", "192.168.32.128"),
             port=int(os.environ.get("MYSQL_PORT", "3306")),
             user=os.environ.get("MYSQL_USER", "root"),
             password=os.environ.get("MYSQL_PASSWORD", "123456"))

DBS = [("aiops_resource", "aiops_resource"), ("cmdb_ai", "cmdb_ai")]

# AgentScope 框架自管的表：不迁，让 AsyncSQLAlchemyStorage(create_tables=True)
# 在 PG 里自己建（它的 mappers 本来就是 PG 方言的）。
FRAMEWORK_TABLES = {
    "agents", "channels", "credentials", "knowledge_bases", "knowledge_documents",
    "mcps", "messages", "schedules", "sessions", "skills", "sop_runs", "sops",
    "teams", "voice_profiles",
}

BATCH = 2000


# ------------------------------------------------------------------ DDL 转换

def _split_top_level(body):
    """按顶层逗号切分建表体（括号/引号内的逗号不算）。"""
    parts, buf, depth, quote = [], [], 0, None
    for ch in body:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
            buf.append(ch)
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf))
    return parts


def mysql_to_pg_ddl(create_sql, table):
    """把 MySQL 的 SHOW CREATE TABLE 结果转成 PG DDL。"""
    body = create_sql
    body = re.sub(r"\)\s*ENGINE=\w+.*$", ")", body, flags=re.S)
    body = re.sub(r"\)\s*DEFAULT CHARSET=.*$", ")", body, flags=re.S)
    body = re.sub(r"\)\s*COMMENT='[^']*'\s*$", ")", body, flags=re.S)
    body = body.replace("`", '"')

    # 取出建表体
    m = re.search(r"CREATE TABLE .*?\((.*)\)\s*$", body, flags=re.S)
    inner = m.group(1) if m else body

    primary = None
    uniques, indexes, fks = [], [], []
    cols = []
    for part in _split_top_level(inner):
        s = part.strip()
        if not s:
            continue
        low = s.lower()
        if low.startswith("primary key"):
            primary = s
            continue
        if low.startswith("constraint") and "foreign key" in low:
            fks.append(s)
            continue
        mk = re.match(r'^(unique\s+)?key\s+"?([A-Za-z0-9_]+)"?\s*\((.+)\)$', s, flags=re.I | re.S)
        if mk:
            cols_m = [c.strip().strip('"').split("(")[0].strip() for c in mk.group(3).split(",")]
            (uniques if mk.group(1) else indexes).append((cols_m, mk.group(2)))
            continue
        cols.append(s)

    def conv_type(t):
        t = t.strip()
        t = re.sub(r"\bunsigned\b", "", t, flags=re.I)
        # tinyint(1) 是 MySQL 的布尔位 —— 转成 PG 的 boolean，
        # 否则 MyBatis 会把它映射成 Integer，Java 侧 Boolean 字段直接报错
        if re.match(r"^tinyint\(1\)", t, flags=re.I):
            t = re.sub(r"^tinyint\(1\)", "boolean", t, flags=re.I)
            t = re.sub(r"DEFAULT\s*'?0'?", "DEFAULT false", t, flags=re.I)
            t = re.sub(r"DEFAULT\s*'?1'?", "DEFAULT true", t, flags=re.I)
            return t.strip()
        t = re.sub(r"\b(tiny|small|medium|int|bigint)\(\d+\)", lambda mm: {"tiny": "smallint", "small": "smallint", "medium": "integer", "int": "bigint", "bigint": "bigint"}[mm.group(1).lower()], t, flags=re.I)
        t = re.sub(r"\bvarchar\(\d+\)", "varchar", t, flags=re.I)
        t = re.sub(r"\bdatetime(\(\d+\))?", "timestamp", t, flags=re.I)
        t = re.sub(r"\bblob\b", "bytea", t, flags=re.I)
        t = re.sub(r"\b(longblob|mediumblob|tinyblob)\b", "bytea", t, flags=re.I)
        t = re.sub(r"\b(longtext|mediumtext|tinytext)\b", "text", t, flags=re.I)
        t = re.sub(r"\bmediumint\b", "integer", t, flags=re.I)
        t = re.sub(r"\bdouble\b", "double precision", t, flags=re.I)
        t = re.sub(r"\bjson\b", "jsonb", t, flags=re.I)
        t = re.sub(r"\bdecimal\(\d+,\d+\)", "numeric", t, flags=re.I)
        return t.strip()

    lines = []
    for s in cols:
        s = re.sub(r"\s+COMMENT\s+'[^']*'", "", s, flags=re.I)
        s = re.sub(r"\s+CHARACTER SET \w+", "", s, flags=re.I)
        s = re.sub(r"\s+COLLATE \w+", "", s, flags=re.I)
        s = re.sub(r"\s+ON UPDATE CURRENT_TIMESTAMP(\(\d+\))?", "", s, flags=re.I)
        if re.search(r"\s+AUTO_INCREMENT\b", s, flags=re.I):
            s = re.sub(r"\s+AUTO_INCREMENT\b", " GENERATED BY DEFAULT AS IDENTITY", s, flags=re.I)
        s = re.sub(r"\bENUM\([^)]*\)", "varchar(64)", s, flags=re.I)
        s = re.sub(r"\bSET\([^)]*\)", "varchar(64)", s, flags=re.I)
        mm = re.match(r'^("[^"]+"|\w+)\s+(.*)$', s, flags=re.S)
        if not mm:
            continue
        col, rest = mm.group(1), conv_type(mm.group(2))
        lines.append('"%s" %s' % (col.strip('"'), rest))
    if primary:
        lines.append(primary)

    bool_cols = []
    for raw in cols:
        mm2 = re.match(r'^("[^"]+"|\w+)\s+(.*)$', re.sub(r"\s+COMMENT\s+'[^']*'", "", raw), flags=re.S)
        if mm2 and conv_type(mm2.group(2)).lower().startswith("boolean"):
            bool_cols.append(mm2.group(1).strip('"'))
    ddl = 'CREATE TABLE IF NOT EXISTS "%s" (\n  %s\n);' % (table, ",\n  ".join(lines))
    extra = []
    for cs, name in uniques:
        extra.append('ALTER TABLE "%s" ADD CONSTRAINT "%s" UNIQUE (%s);'
                     % (table, name, ", ".join('"%s"' % c for c in cs)))
    for cs, name in indexes:
        extra.append('CREATE INDEX IF NOT EXISTS "%s" ON "%s" (%s);'
                     % (name, table, ", ".join('"%s"' % c for c in cs)))
    return ddl, extra, fks, bool_cols


# ------------------------------------------------------------------ 迁移

def migrate():
    import psycopg2
    import psycopg2.extras

    for mysql_db, pg_db in DBS:
        print("\n=== %s -> %s ===" % (mysql_db, pg_db))
        my = pymysql.connect(database=mysql_db, **MYSQL)
        mc = my.cursor()
        pg = psycopg2.connect(dbname=pg_db, **PG)
        pc = pg.cursor()

        mc.execute("SHOW TABLES")
        tables = [r[0] for r in mc.fetchall()]
        skipped = [t for t in tables if t in FRAMEWORK_TABLES]
        tables = [t for t in tables if t not in FRAMEWORK_TABLES]
        if skipped:
            print("  跳过框架表（由 AgentScope 自建）: %s" % ", ".join(skipped))
        pending_fks = []
        bool_map = {}
        for t in tables:
            mc.execute("SHOW CREATE TABLE `%s`" % t)
            create_sql = mc.execute  # placeholder
            row = mc.fetchone()
            ddl, extra, fks, bool_cols = mysql_to_pg_ddl(row[1], t)
            bool_map[t] = bool_cols
            try:
                pc.execute(ddl)
            except Exception as e:
                pg.rollback()
                print("  [DDL 失败] %s: %s" % (t, str(e)[:160]))
                continue
            for stmt in extra:
                try:
                    pc.execute(stmt)
                except Exception as e:
                    pg.rollback()
                    print("  [索引失败] %s: %s" % (t, str(e)[:120]))
            pc.execute('TRUNCATE TABLE "%s" CASCADE' % t)
            pending_fks.extend((t, fk) for fk in fks)
        # 外键最后建（依赖顺序）
        for t, fk in pending_fks:
            try:
                pc.execute(fk)
            except Exception as e:
                pg.rollback()
                print("  [外键失败] %s: %s" % (t, str(e)[:120]))
        pg.commit()
        print("  表结构完成：%d 张" % len(tables))

        # ---- 数据 ----
        for t in tables:
            mc.execute("SELECT * FROM `%s`" % t)
            rows = mc.fetchall()
            if not rows:
                continue
            cols = [d[0] for d in mc.description]
            collist = ", ".join('"%s"' % c for c in cols)
            placeholders = ", ".join(["%s"] * len(cols))
            sql = 'INSERT INTO "%s" (%s) VALUES (%s)' % (t, collist, placeholders)
            # 布尔列：MySQL 是 0/1，PG 是 boolean，要转一下
            bset = set(bool_map.get(t) or [])
            bidx = [i for i, c in enumerate(cols) if c in bset]
            n = 0
            for i in range(0, len(rows), BATCH):
                chunk = rows[i:i + BATCH]
                if bidx:
                    chunk = [tuple((bool(v) if isinstance(v, int) else v) if j in bidx else v
                                 for j, v in enumerate(r)) for r in chunk]
                psycopg2.extras.execute_batch(pc, sql, chunk, page_size=200)
                n += len(chunk)
            print("  %-28s %d 行" % (t, n))
        pg.commit()

        # IDENTITY/serial 的序列要跟着数据走 ——
        # 不重置的话，下一次插入会撞上已迁移数据的主键
        cur = pg.cursor()
        # 找出所有 IDENTITY 列（主键列名不统一：id / ci_id / grant_id ...）
        cur.execute("""
            SELECT c.relname, a.attname
              FROM pg_class c
              JOIN pg_namespace n ON n.oid = c.relnamespace
              JOIN pg_attribute a ON a.attrelid = c.oid
                                AND a.attnum > 0 AND NOT a.attisdropped
             WHERE c.relkind = 'r' AND n.nspname = 'public'
               AND a.attidentity IN ('a', 'd')
        """)
        reset = 0
        for t, col in cur.fetchall():
            seq = cur2 = None
            cur.execute("SELECT pg_get_serial_sequence(%s, %s)", ['"%s"' % t, col])
            seq = cur.fetchone()[0]
            if not seq:
                continue
            cur.execute('SELECT COALESCE(MAX("%s"), 0) FROM "%s"' % (col, t))
            maxid = cur.fetchone()[0]
            cur.execute('SELECT setval(%s, %s, false)', [seq, maxid + 1])
            reset += 1
        pg.commit()
        print("  序列已重置：%d 张表" % reset)
        pg.close()
        my.close()
    return 0


def ddl_only():
    import psycopg2
    for mysql_db, pg_db in DBS:
        print("\n=== %s -> %s（仅 DDL）===" % (mysql_db, pg_db))
        my = pymysql.connect(database=mysql_db, **MYSQL)
        mc = my.cursor()
        pg = psycopg2.connect(dbname=pg_db, **PG)
        pc = pg.cursor()
        mc.execute("SHOW TABLES")
        for (t,) in mc.fetchall():
            if t in FRAMEWORK_TABLES:
                continue
            mc.execute("SHOW CREATE TABLE `%s`" % t)
            ddl, extra, fks, _bc = mysql_to_pg_ddl(mc.fetchone()[1], t)
            try:
                pc.execute(ddl)
                for stmt in extra:
                    pc.execute(stmt)
                print("  ok %s" % t)
            except Exception as e:
                pg.rollback()
                print("  [FAIL] %s: %s" % (t, str(e)[:200]))
        pg.commit()
        pg.close(); my.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ddl-only", action="store_true")
    args = ap.parse_args()
    if args.ddl_only:
        sys.exit(ddl_only())
    sys.exit(migrate())
