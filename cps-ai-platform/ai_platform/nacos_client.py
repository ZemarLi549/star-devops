# -*- coding: utf-8 -*-
"""AI 能力平台的 Nacos 注册（注册中心）。

只用标准库 + 仓库里共享的 scripts/python/nacos_register.py，
不引第三方 SDK。注册失败不影响服务启动。
"""
import os
import sys

_COMMON_LIB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts", "python")
if os.path.isdir(_COMMON_LIB) and _COMMON_LIB not in sys.path:
    sys.path.insert(0, _COMMON_LIB)

SERVICE_NAME = "cps-ai-platform"


def register_current_service(port, service_name=None):
    """注册本进程到 Nacos，返回 registrar（退出时调 stop() 注销）。"""
    from nacos_register import NacosRegistrar
    from ai_platform import config as cfg

    settings = cfg.nacos_settings()
    reg = NacosRegistrar(
        service_name or SERVICE_NAME,
        port,
        server_addr=settings["server_addr"],
        namespace=settings["namespace"],
        group=settings["registry_group"],
    )
    ok = reg.start()
    print("Nacos 注册：%s（%s:%s group=%s namespace=%s）" % (
        "成功" if ok else "失败", reg.ip, reg.port, reg.group, reg.namespace))
    return reg
