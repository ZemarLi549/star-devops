#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 skills/ 目录下的 SKILL.md 同步进 cmdb_skill 表。

skills/<code>/SKILL.md 是技能的**源头**（AgentScope 原生约定），
后台管理台改了库里的内容之后，也可以用本脚本把文件版本覆盖回去。

用法：
    python3 scripts/sync_skills.py [--skills-dir <目录>]
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai_platform import config as cfg
from ai_platform import repository as repo

# 技能源目录：默认在 CMDB 服务那边（CMDB 相关的技能）
DEFAULT_SKILLS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "cps-cmdb-service", "skills")

FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)


def parse_skill(path):
    """解析 SKILL.md，返回 (name, description, body, title)。"""
    with open(path, "r", encoding="utf-8") as fh:
        raw = fh.read()
    m = FRONTMATTER.match(raw)
    name, desc, title = "", "", ""
    body = raw
    if m:
        front = m.group(1)
        body = raw[m.end():]
        for line in front.splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k = k.strip().lower()
            v = v.strip().strip("'\"")
            if k == "name":
                name = v
            elif k == "description":
                desc = v
            elif k == "title":
                title = v
    return name, desc, body.strip(), title


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-dir", default=DEFAULT_SKILLS_DIR)
    args = ap.parse_args()
    skills_dir = args.skills_dir

    conn = repo.get_conn(cfg.get_config())
    if not os.path.isdir(skills_dir):
        print("找不到 skills 目录: %s" % skills_dir)
        return 1
    n = 0
    for code in sorted(os.listdir(skills_dir)):
        d = os.path.join(skills_dir, code)
        skill_md = os.path.join(d, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        name, desc, body, title = parse_skill(skill_md)
        exists = repo._rows(conn, "SELECT skill_id FROM cmdb_skill WHERE skill_code = %s", [code])
        if exists:
            repo._execute(conn,
                          "UPDATE cmdb_skill SET name = %s, description = %s, "
                          "content_md = %s, modify_time = CURRENT_TIMESTAMP "
                          "WHERE skill_code = %s",
                          [title or name or code, desc, body, code])
            print("updated skill:", code)
        else:
            repo._execute(conn,
                          "INSERT INTO cmdb_skill (skill_code, name, description, version, "
                          "source_type, content_md, status, create_time, modify_time) "
                          "VALUES (%s, %s, %s, '1.0.0', 'local', %s, 'enabled', "
                          "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                          [code, name or code, desc, body])
            print("inserted skill:", code)
        n += 1
    print("同步完成，共 %d 个技能" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
