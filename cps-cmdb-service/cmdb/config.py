# -*- coding: utf-8 -*-
"""配置加载：与 cps-ai-productivity-service 保持一致的风格。

支持 ${NAME:default} 形式的占位符，默认值取环境变量。
"""
import os
import re

import yaml

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::([^}]*))?\}")

_CONFIG = None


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
    global _CONFIG
    if _CONFIG is not None:
        return _CONFIG
    config_file = path or os.environ.get("CONFIG_FILE") or \
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "config", "application.yaml")
    with open(config_file, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    _CONFIG = _walk_env(raw)
    return _CONFIG


def get_config():
    return load_config()
