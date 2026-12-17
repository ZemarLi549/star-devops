#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把本地配置文件发布到 Nacos 配置中心。

Nacos 是配置中心：服务启动时**优先读 Nacos**，本地文件只是兜底/种子。
所以改了本地配置之后，要跑一次这个脚本把它推上去，服务重启才生效。

用法：
    # 发布全部（auth-all + 三个 Python 服务）
    python3 scripts/nacos/publish_config.py

    # 只发布一个
    python3 scripts/nacos/publish_config.py <本地文件> --group <group> --data-id <dataId>

    # 只看 Nacos 里现在是什么（不发布）
    python3 scripts/nacos/publish_config.py --show
"""
import argparse
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts", "python"))

from nacos_config import fetch_config, publish_config  # noqa: E402

NAMESPACE = os.environ.get("NACOS_NAMESPACE", "st-observable")
SERVER = os.environ.get("NACOS_SERVER_ADDR", "192.168.32.128:8848")

# 服务 → (本地文件, group, dataId)
TARGETS = [
    ("auth-all", os.path.join(ROOT_DIR, "auth-all", "local-dev-application.yaml"),
     "auth-all", "application.yaml"),
    ("cps-cmdb-service", os.path.join(ROOT_DIR, "cps-cmdb-service", "config", "application.yaml"),
     "cps-cmdb-service", "application.yaml"),
    ("cps-ai-platform", os.path.join(ROOT_DIR, "cps-ai-platform", "config", "application.yaml"),
     "cps-ai-platform", "application.yaml"),
    ("cps-ai-productivity-service",
     os.path.join(ROOT_DIR, "cps-ai-productivity-service", "config", "application.yaml"),
     "cps-ai-productivity-service", "application.yaml"),
]


def show(args):
    for name, path, group, data_id in TARGETS:
        text = fetch_config(data_id, group=group, namespace=NAMESPACE, server_addr=SERVER)
        state = "有" if text else "**缺**"
        print("%-32s %-10s group=%-32s dataId=%s" % (name, state, group, data_id))


def publish_all(args):
    failed = 0
    for name, path, group, data_id in TARGETS:
        if not os.path.exists(path):
            print("跳过 %s：找不到 %s" % (name, path))
            continue
        with open(path, "r", encoding="utf-8") as fh:
            content = fh.read()
        ok = publish_config(content, data_id, group=group, namespace=NAMESPACE, server_addr=SERVER)
        print("%-32s 发布 %s（group=%s dataId=%s）" % (name, "成功" if ok else "失败", group, data_id))
        if not ok:
            failed += 1
    return 1 if failed else 0


def publish_one(args):
    path = args.file
    if not os.path.exists(path):
        print("找不到文件：%s" % path)
        return 1
    with open(path, "r", encoding="utf-8") as fh:
        content = fh.read()
    group = args.group or os.path.splitext(os.path.basename(path))[0]
    data_id = args.data_id or "application.yaml"
    ok = publish_config(content, data_id, group=group, namespace=args.namespace, server_addr=SERVER)
    print("发布 %s -> group=%s dataId=%s : %s" % (path, group, data_id, "成功" if ok else "失败"))
    return 0 if ok else 1


def main():
    parser = argparse.ArgumentParser(description="发布本地配置到 Nacos 配置中心")
    parser.add_argument("file", nargs="?", help="要发布的本地配置文件")
    parser.add_argument("--group", help="Nacos group")
    parser.add_argument("--data-id", dest="data_id", help="Nacos dataId")
    parser.add_argument("--namespace", default=NAMESPACE, help="Nacos 命名空间")
    parser.add_argument("--show", action="store_true", help="只看 Nacos 里现在有什么")
    args = parser.parse_args()

    if args.show:
        show(args)
        return 0
    if args.file:
        return publish_one(args)
    return publish_all(args)


if __name__ == "__main__":
    sys.exit(main())
