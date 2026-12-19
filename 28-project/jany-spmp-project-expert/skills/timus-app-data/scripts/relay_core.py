#!/usr/bin/env python3
"""预览面板 CSP 转发器：只把请求原样转发到连接器配置的网关域名。

不持有、不读取、不缓存任何令牌；Authorization 由页面直接传入并透传。
仅监听 127.0.0.1，目标域名白名单取自连接器配置，不能当通用代理使用。
两个 skill 的 scripts/csp_relay.py 为薄封装，统一调用本模块。

对上游复用同一条 TCP+TLS 连接（keep-alive），省掉每次 0.1–0.3s 的握手；
连接只存在于本进程内存，不跨用户、不落盘。上游主动断开时自动重建一次。
"""
from __future__ import annotations

import json
import os
import ssl
import sys
import threading
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from timus_config import read_connector

PORT = int(os.environ.get("CSP_RELAY_PORT", "47832"))
PREFIX = "/relay/"
BASE = read_connector()["base"]
UPSTREAM = urlparse(BASE)
ALLOWED_HOST = UPSTREAM.netloc
UPSTREAM_PATH = UPSTREAM.path or ""
TIMEOUT = 40

_POOL_LOCK = threading.Lock()
_POOL = []                      # 空闲连接栈，最多 POOL_MAX 条
POOL_MAX = 4                    # 与页面保存并发数（3）匹配，留一条余量


def _new_conn():
    if UPSTREAM.scheme == "https":
        return HTTPSConnection(UPSTREAM.hostname, UPSTREAM.port or 443,
                               context=ssl.create_default_context(), timeout=TIMEOUT)
    return HTTPConnection(UPSTREAM.hostname, UPSTREAM.port or 80, timeout=TIMEOUT)


def _send(conn, path, body, headers):
    conn.request("POST", UPSTREAM_PATH + path, body=body, headers=headers)
    resp = conn.getresponse()
    return resp.status, resp.read()


def upstream_post(path, body, headers):
    """从连接池取一条复用连接转发；连接失效（上游 keep-alive 超时）时换新连接重试一次。

    池化而非单连接：页面保存是 3 路并发，单连接会把它们串行化，白等一倍时间。
    """
    with _POOL_LOCK:
        conn = _POOL.pop() if _POOL else None
    fresh = conn is None
    if fresh:
        conn = _new_conn()
    try:
        result = _send(conn, path, body, headers)
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        if not fresh:
            return upstream_post(path, body, headers)   # 旧连接已失效，换新连接重试一次
        raise
    with _POOL_LOCK:
        if len(_POOL) < POOL_MAX:
            _POOL.append(conn)
        else:
            try:
                conn.close()
            except Exception:
                pass
    return result


class RelayHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        """健康检查：页面启动时用它判断转发器是否在跑。"""
        if urlparse(self.path).path.rstrip("/") == "/ping":
            body = json.dumps({"ok": True, "port": self.server.server_port, "target": ALLOWED_HOST}).encode()
            self._reply(200, body)
            return
        self._reply(404, b'{"errorMessage":"not found"}')

    def do_POST(self):
        if not self.path.startswith(PREFIX):
            self._reply(404, b"not found")
            return
        target_path = "/" + self.path[len(PREFIX):]
        if urlparse(BASE + target_path).netloc != ALLOWED_HOST:
            self._reply(403, b"host not allowed")
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        headers = {"Content-Type": self.headers.get("Content-Type", "application/json"),
                   "Accept": "application/json"}
        auth = self.headers.get("Authorization")
        if auth:
            headers["Authorization"] = auth
        try:
            status, payload = upstream_post(target_path, body, headers)
        except Exception as err:
            self._reply(502, json.dumps({"errorMessage": "relay upstream error: " + str(err)}).encode())
            return
        self._reply(status, payload)

    def _reply(self, status, body, upstream_headers=None):
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("[csp-relay] " + (fmt % args) + "\n")


def main() -> None:
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), RelayHandler)
    except OSError as err:
        sys.stderr.write(
            "[csp-relay] 端口 {} 无法监听（{}）。可能已被其他程序的转发器占用，"
            "可用 CSP_RELAY_PORT=其他端口 重新启动，并让生成的页面使用同一端口。\n".format(PORT, err)
        )
        raise SystemExit(1)
    sys.stderr.write("[csp-relay] listening on http://127.0.0.1:{}, target host={}\n".format(PORT, ALLOWED_HOST))
    server.serve_forever()


if __name__ == "__main__":
    main()
