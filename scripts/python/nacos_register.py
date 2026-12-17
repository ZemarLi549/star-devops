# -*- coding: utf-8 -*-
"""极简 Nacos 注册器（零依赖，只用标准库）。

为什么不用 nacos-sdk-python：
  - 三个 Python 服务各有各的运行环境，引入 SDK 意味着三份依赖 + 版本对齐；
  - 我们只需要「注册 + 心跳 + 注销」三个动作，Nacos v1 OpenAPI 就够了。

行为：
  - 注册：POST   /nacos/v1/ns/instance
  - 心跳：PUT    /nacos/v1/ns/instance/beat   （默认 5s 一次；
            Nacos 侧 15s 没收到心跳就把实例摘掉，所以心跳不能停）
  - 注销：DELETE /nacos/v1/ns/instance
  - 任何异常都只打日志，**不抛**——注册是锦上添花，服务本身不依赖 Nacos。

用法：
    from nacos_register import NacosRegistrar
    reg = NacosRegistrar("cps-cmdb-service", port=9070)
    reg.start()          # 注册 + 后台心跳线程
    ...
    reg.stop()           # 注销（进程退出时调用）
"""
import json
import sys
import logging
import os
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

LOG = logging.getLogger("nacos_register")

DEFAULT_SERVER = os.environ.get("NACOS_SERVER_ADDR", "192.168.32.128:8848")
DEFAULT_NAMESPACE = os.environ.get("NACOS_NAMESPACE", "st-observable")
DEFAULT_GROUP = os.environ.get("NACOS_GROUP", "DEFAULT_GROUP")
DEFAULT_USERNAME = os.environ.get("NACOS_USERNAME", "")
DEFAULT_PASSWORD = os.environ.get("NACOS_PASSWORD", "")


def local_ip(server_addr: str = DEFAULT_SERVER) -> str:
    """取本机对外 IP（连一下 Nacos 的 UDP，拿到本机出口地址，不发包）。"""
    host = server_addr.split(":")[0]
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1)
        s.connect((host, 9))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception as exc:  # pragma: no cover - 网络异常
        LOG.debug("探测本机 IP 失败: %s", exc)
    return socket.gethostbyname(socket.gethostname())


class NacosRegistrar(object):
    """把本进程注册成一个临时实例到 Nacos。"""

    def __init__(self, service_name, port, ip=None, server_addr=None, namespace=None,
                 group=None, metadata=None, heartbeat_interval=5.0,
                 username=None, password=None):
        self.service_name = service_name
        self.port = int(port)
        self.server_addr = (server_addr or DEFAULT_SERVER).replace("http://", "").replace("https://", "").rstrip("/")
        self.namespace = namespace or DEFAULT_NAMESPACE
        self.group = group or DEFAULT_GROUP
        self.ip = ip or os.environ.get("NACOS_REGISTER_IP") or local_ip(self.server_addr)
        self.metadata = metadata or {}
        self.heartbeat_interval = float(heartbeat_interval)
        self.username = username if username is not None else DEFAULT_USERNAME
        self.password = password if password is not None else DEFAULT_PASSWORD

        self._access_token = None
        self._stop = threading.Event()
        self._thread = None

    # ------------------------------------------------------------ HTTP

    def _url(self, path):
        return "http://%s/nacos/v1/%s" % (self.server_addr, path)

    def _request(self, method, path, params=None, body=None, retry_auth=True):
        url = self._url(path)
        if params:
            url = url + "?" + urllib.parse.urlencode(params, safe="[]")
        data = None
        headers = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self._access_token:
            headers["accessToken"] = self._access_token

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                text = resp.read().decode("utf-8", "replace")
                return resp.status, text
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", "replace")
            # 鉴权失效：登录一次再重试
            if exc.code in (401, 403) and retry_auth and self.username:
                LOG.warning("Nacos 返回 %s，重新登录后重试", exc.code)
                self._access_token = None
                self._login()
                return self._request(method, path, params, body, retry_auth=False)
            return exc.code, text
        except Exception as exc:
            return 0, str(exc)

    def _login(self):
        if not self.username:
            return None
        status, text = self._request("POST", "auth/login",
                                     {"username": self.username, "password": self.password},
                                     retry_auth=False)
        try:
            token = json.loads(text).get("accessToken")
        except Exception:
            token = None
        if status == 200 and token:
            self._access_token = token
            LOG.info("Nacos 登录成功")
            return token
        LOG.warning("Nacos 登录失败（HTTP %s）：%s", status, text[:200])
        return None

    # ---------------------------------------------------------- 动作

    def _common_params(self):
        return {
            "serviceName": self.service_name,
            "groupName": self.group,
            "namespaceId": self.namespace,
            "ip": self.ip,
            "port": self.port,
        }

    def register(self):
        if self._access_token is None and self.username:
            self._login()
        params = self._common_params()
        params["ephemeral"] = "true"
        if self.metadata:
            params["metadata"] = json.dumps(self.metadata, ensure_ascii=False)
        status, text = self._request("POST", "ns/instance", params)
        if status == 200 and text.strip().lower().startswith("ok"):
            LOG.info("已注册到 Nacos：%s:%s/%s@%s", self.ip, self.port, self.service_name, self.namespace)
            return True
        LOG.warning("注册到 Nacos 失败（HTTP %s）：%s", status, text[:200])
        return False

    def beat(self):
        beat = {
            "serviceName": self.service_name,
            "groupName": self.group,
            "ip": self.ip,
            "port": self.port,
            "weight": 1.0,
            "metadata": self.metadata,
        }
        params = self._common_params()
        params["ephemeral"] = "true"
        params["beat"] = json.dumps(beat, ensure_ascii=False)
        status, text = self._request("PUT", "ns/instance/beat", params)
        if status == 200:
            return True
        # 心跳失败多半是实例掉了，重新注册一次
        LOG.warning("Nacos 心跳失败（HTTP %s）：%s", status, text[:200])
        self.register()
        return False

    def deregister(self):
        params = self._common_params()
        params["ephemeral"] = "true"
        status, text = self._request("DELETE", "ns/instance", params)
        if status == 200:
            LOG.info("已从 Nacos 注销：%s:%s/%s", self.ip, self.port, self.service_name)
            return True
        LOG.warning("从 Nacos 注销失败（HTTP %s）：%s", status, text[:200])
        return False

    # ---------------------------------------------------------- 生命周期

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.beat()
            except Exception as exc:  # pragma: no cover
                LOG.warning("Nacos 心跳异常: %s", exc)
            self._stop.wait(self.heartbeat_interval)

    def start(self):
        """注册并起后台心跳线程。失败也不抛——服务照常起。"""
        try:
            if not self.register():
                return False
            self._thread = threading.Thread(target=self._loop, name="nacos-heartbeat", daemon=True)
            self._thread.start()
            return True
        except Exception as exc:
            LOG.warning("Nacos 注册异常（不影响服务启动）: %s", exc)
            return False

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        try:
            self.deregister()
        except Exception:
            pass


def register_service(service_name, port, **kwargs):
    """便捷入口：返回 registrar（调用方负责在退出时 stop()）。"""
    reg = NacosRegistrar(service_name, port, **kwargs)
    reg.start()
    return reg


if __name__ == "__main__":
    # 自测：python3 nacos_register.py <service-name> <port>
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    name = sys.argv[1] if len(sys.argv) > 1 else "cli-test"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9999
    r = NacosRegistrar(name, port)
    print("注册:", r.register())
    print("心跳:", r.beat())
    print("实例:", r.ip, r.port, r.service_name, r.namespace)
    r.deregister()
