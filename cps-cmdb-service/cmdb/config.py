# -*- coding: utf-8 -*-
"""配置加载：与 cps-ai-productivity-service 保持一致的风格。

支持 ${NAME:default} 形式的占位符，默认值取环境变量。

配置来源（Nacos 配置中心优先）：
  1. Nacos 命名空间 st-observable，group=cps-cmdb-service，dataId=application.yaml
  2. 取不到就退回本地 config/application.yaml（本地文件同时是发布到 Nacos 的种子）
启动日志会打印这次用的是哪一份。
"""
import os
import re
import sys

import yaml

# 共享的 Nacos 工具（仓库 scripts/python）。生产部署目录里没有这个路径，
# 找不到就跳过，配置退回本地文件。
_COMMON_LIB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts", "python")
if os.path.isdir(_COMMON_LIB) and _COMMON_LIB not in sys.path:
    sys.path.insert(0, _COMMON_LIB)

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::([^}]*))?\}")

_CONFIG = None
_CONFIG_SOURCE = None


def nacos_settings():
    """本服务在 Nacos 里的坐标（可用环境变量覆盖）。

    - group / data_id：**配置中心**里本服务配置的坐标
    - registry_group：**注册中心**里的组（服务实例注册在哪一组）
      统一用 DEFAULT_GROUP，网关侧 discovery_args.group_name 才能写成同一个值
    """
    return {
        "data_id": os.environ.get("NACOS_DATA_ID", "application.yaml"),
        "group": os.environ.get("NACOS_GROUP", "cps-cmdb-service"),
        "registry_group": os.environ.get("NACOS_REGISTRY_GROUP", "DEFAULT_GROUP"),
        "namespace": os.environ.get("NACOS_NAMESPACE", "st-observable"),
        "server_addr": os.environ.get("NACOS_SERVER_ADDR", "192.168.32.128:8848"),
    }


def _load_from_nacos(config_file):
    """返回 (配置, 来源)；Nacos 不可用时返回本地文件。"""
    try:
        from nacos_config import load_config as _nacos_load
    except ImportError:
        return None, "local"
    settings = nacos_settings()
    try:
        raw, source = _nacos_load(
            config_file,
            data_id=settings["data_id"],
            group=settings["group"],
            namespace=settings["namespace"],
            server_addr=settings["server_addr"],
            prefer_nacos=os.environ.get("NACOS_CONFIG_ENABLED", "true").lower() != "false",
        )
        return raw, source
    except Exception as exc:
        print("Nacos 配置读取失败（改用本地文件）：%s" % exc)
        return None, "local"


def _substitute(value):
    if isinstance(value, str):
        def repl(m):
            name = m.group(1)
            default = m.group(2)
            return os.environ.get(name, default if default is not None else "")
        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _substitute(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_substitute(v) for v in value]
    return value


def _walk_env(value):
    """把整段文本里的 ${VAR} 替换掉（用于 URL 之类的长字符串）。"""
    if isinstance(value, str):
        return _substitute(value)
    if isinstance(value, dict):
        return {k: _walk_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_walk_env(v) for v in value]
    return value


def load_config(path=None):
    global _CONFIG, _CONFIG_SOURCE
    if _CONFIG is not None:
        return _CONFIG
    config_file = path or os.environ.get("CONFIG_FILE") or \
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "config", "application.yaml")
    raw, source = _load_from_nacos(config_file)
    if raw is None:
        with open(config_file, "r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        source = "local"
    _CONFIG_SOURCE = source
    _CONFIG = _walk_env(raw)
    return _CONFIG


def get_config():
    return load_config()


def config_source():
    """本次配置来自 Nacos 还是本地文件（启动日志用）。"""
    load_config()
    return _CONFIG_SOURCE
