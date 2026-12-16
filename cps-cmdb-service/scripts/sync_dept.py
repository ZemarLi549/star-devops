#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把平台的部门树（aiops_resource.sys_department）同步到 CMDB 侧（cmdb_dept）。

为什么要有这张镜像表：
  - 平台的 sys_department 只有 parent_id，部门统计要按「本部门 + 所有子部门」
    聚合，每次递归很慢
  - cmdb_dept 额外存 dept_path / path_name，路径查询一次索引扫描搞定
  - 两棵树用 platform_dept_id 关联，cmdb_dept 只是 sys_department 的物化路径视图

用法：
    python3 scripts/sync_dept.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cmdb import config as cfg
from cmdb import repository as repo


def main():
    conf = cfg.get_config()
    conn = repo.get_conn(conf)

    # 1) 读平台部门树
    rows = repo._rows(conn, "SELECT dept_id, dept_code, dept_name, parent_id, sort_num, isvalid "
                            "FROM sys_department ORDER BY dept_id", [])
    if not rows:
        print("平台 sys_department 为空，先在 auth-all 里建部门再同步")
        return 1

    by_id = {r["dept_id"]: r for r in rows}

    def path_of(dept_id):
        """自底向上拼出 dept_path / path_name。"""
        names, cur = [], dept_id
        seen = set()
        while cur and cur in by_id and cur not in seen:
            seen.add(cur)
            names.append(by_id[cur]["dept_name"])
            cur = by_id[cur]["parent_id"]
        names.reverse()
        return "/".join(names), "/".join(names)

    # 2) 写 cmdb_dept
    for r in rows:
        dept_path, path_name = path_of(r["dept_id"])
        exists = repo._rows(conn, "SELECT dept_id FROM cmdb_dept WHERE platform_dept_id = %s",
                            [r["dept_id"]])
        if exists:
            repo._execute(conn,
                          "UPDATE cmdb_dept SET dept_code = %s, dept_name = %s, parent_id = %s, "
                          "dept_path = %s, path_name = %s, sort_num = %s, isvalid = %s, "
                          "modify_time = CURRENT_TIMESTAMP WHERE platform_dept_id = %s",
                          [r["dept_code"], r["dept_name"],
                           r["parent_id"] or 0, dept_path, path_name,
                           r["sort_num"] or 0, bool(r["isvalid"]),
                           r["dept_id"]])
        else:
            repo._execute(conn,
                          "INSERT INTO cmdb_dept (platform_dept_id, dept_code, dept_name, parent_id, "
                          "dept_path, path_name, sort_num, isvalid, create_time, modify_time) "
                          "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, "
                          "CURRENT_TIMESTAMP)",
                          [r["dept_id"], r["dept_code"], r["dept_name"],
                           r["parent_id"] or 0, dept_path, path_name,
                           r["sort_num"] or 0, bool(r["isvalid"])])
    print("已同步 %d 个部门到 cmdb_dept" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
