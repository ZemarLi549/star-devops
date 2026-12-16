#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 CMDB 域的工具注册表同步成 cmdb_plugin（= 可被授权下放的能力）。

工具实现在 CMDB 域（`cmdb/ai_tools.py` 的 TOOL_REGISTRY），
平台侧只登记「有哪些能力、怎么描述」，实际调用走 MCP。

用法：
    python3 scripts/sync_plugins.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cmdb import ai_tools
from cmdb import config as cfg
from cmdb import repository as repo


def main():
    conn = repo.get_ai_conn(cfg.get_config())
    n = 0
    for name, _fn, desc in ai_tools.TOOL_REGISTRY:
        entry = "cmdb-local"          # 实际调用走 CMDB 的 MCP Server
        config = json.dumps({"tool": name, "mcp": "cmdb-local"}, ensure_ascii=False)
        exists = repo._rows(conn, "SELECT plugin_id FROM cmdb_plugin WHERE plugin_code = %s", [name])
        if exists:
            repo._execute(conn,
                          "UPDATE cmdb_plugin SET name = %s, type = 'cmdb_tool', "
                          "entry = %s, config = %s, status = 'enabled', "
                          "modify_time = CURRENT_TIMESTAMP WHERE plugin_code = %s",
                          [name, entry, config, name])
            print("updated plugin:", name)
        else:
            repo._execute(conn,
                          "INSERT INTO cmdb_plugin (plugin_code, name, type, entry, config, status, "
                          "create_time, modify_time) VALUES (%s, %s, 'cmdb_tool', "
                          "%s, %s, 'enabled', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                          [name, name, entry, config])
            print("inserted plugin:", name)
        n += 1
    print("同步完成，共 %d 个插件" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
