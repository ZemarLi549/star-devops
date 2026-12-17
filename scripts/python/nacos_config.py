# -*- coding: utf-8 -*-
"""从 Nacos 配置中心拉配置（零依赖，只用标准库 urllib）。

用法（服务启动时）：
    from nacos_config import load_config
    conf, source = load_config(
        local_path="config/application.yaml",     # 本地兜底文件
        data_id="application.yaml",                # Nacos 里的 dataId
        group="cps-cmdb-service",                  # Nacos 里的 group
        namespace="st-observable",
    )
    # source == "nacos" 或 "local"

为什么 Nacos 优先：
    配置中心的语义就是「配置在 Nacos，改完刷新，不用改各机器上的文件」。
    本地文件只当**兜底**（Nacos 挂了 / 还没发布配置时），并保证启动日志里
    明确写出这次用的是哪一份，避免「改了本地文件却不生效」的白忙。
"""
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request

LOG = logging.getLogger("nacos_config")

DEFAULT_SERVER = os.environ.get("NACOS_SERVER_ADDR", "192.168.32.128:8848")
DEFAULT_NAMESPACE = os.environ.get("NACOS_NAMESPACE", "st-observable")
DEFAULT_GROUP = os.environ.get("NACOS_GROUP", "DEFAULT_GROUP")
DEFAULT_USERNAME = os.environ.get("NACOS_USERNAME", "")
DEFAULT_PASSWORD = os.environ.get("NACOS_PASSWORD", "")


def _normalize(server_addr):
    return (server_addr or DEFAULT_SERVER).replace("http://", "").replace("https://", "").rstrip("/")


def _login(server_addr, username, password):
    if not username:
        return None
    url = "http://%s/nacos/v1/auth/login?%s" % (
        _normalize(server_addr), urllib.parse.urlencode({"username": username, "password": password}))
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            return json.loads(resp.read().decode("utf-8", "replace")).get("accessToken")
    except Exception as exc:
        LOG.warning("Nacos 登录失败: %s", exc)
        return None


def fetch_config(data_id, group=None, namespace=None, server_addr=None,
                 username=None, password=None):
    """从 Nacos 取配置文本；取不到返回 None。"""
    server_addr = _normalize(server_addr)
    namespace = namespace if namespace is not None else DEFAULT_NAMESPACE
    group = group or DEFAULT_GROUP
    username = username if username is not None else DEFAULT_USERNAME
    password = password if password is not None else DEFAULT_PASSWORD

    params = {"dataId": data_id, "group": group, "tenant": namespace}
    token = _login(server_addr, username, password)
    if token:
        params["accessToken"] = token
    url = "http://%s/nacos/v1/cs/configs?%s" % (server_addr, urllib.parse.urlencode(params))
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            text = resp.read().decode("utf-8", "replace")
            return text if text and "config data not exist" not in text else None
    except urllib.error.HTTPError as exc:
        LOG.warning("Nacos 取配置失败（HTTP %s）：dataId=%s group=%s", exc.code, data_id, group)
        return None
    except Exception as exc:
        LOG.warning("Nacos 取配置异常：%s", exc)
        return None


def publish_config(content, data_id, group=None, namespace=None, server_addr=None,
                   username=None, password=None):
    """把配置文本发布到 Nacos（配置中心的「改配置」入口）。"""
    server_addr = _normalize(server_addr)
    namespace = namespace if namespace is not None else DEFAULT_NAMESPACE
    group = group or DEFAULT_GROUP
    username = username if username is not None else DEFAULT_USERNAME
    password = password if password is not None else DEFAULT_PASSWORD

    params = {"dataId": data_id, "group": group, "tenant": namespace, "type": "yaml"}
    token = _login(server_addr, username, password)
    if token:
        params["accessToken"] = token
    url = "http://%s/nacos/v1/cs/configs?%s" % (server_addr, urllib.parse.urlencode(params))
    # v1 配置接口要的是表单字段 content=...（不是裸 body）
    body = urllib.parse.urlencode({"content": content}).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200 and resp.read().decode("utf-8", "replace").strip().lower() == "true"
    except Exception as exc:
        LOG.warning("发布配置到 Nacos 失败: %s", exc)
        return False


def load_config(local_path, data_id, group=None, namespace=None, server_addr=None,
                username=None, password=None, prefer_nacos=True):
    """先 Nacos 后本地，返回 (配置字典, 来源标记)。

    - prefer_nacos=False 时只用本地文件（离线调试用）
    - Nacos 取不到 / 解析失败 → 自动退回本地文件
    """
    import yaml  # PyYAML，各服务本来就有

    if prefer_nacos:
        text = fetch_config(data_id, group=group, namespace=namespace,
                            server_addr=server_addr, username=username, password=password)
        if text:
            try:
                return (yaml.safe_load(text) or {}), "nacos"
            except Exception as exc:
                LOG.warning("Nacos 配置解析失败，改用本地文件：%s", exc)

    if local_path and os.path.exists(local_path):
        with open(local_path, "r", encoding="utf-8") as fh:
            return (yaml.safe_load(fh) or {}), "local"

    LOG.warning("既没从 Nacos 拿到配置，本地文件也不存在：%s", local_path)
    return {}, "empty"
