#!/usr/bin/env python3
"""预览面板 CSP 转发器：只把请求原样转发到连接器配置的网关域名。

不持有、不读取、不缓存任何令牌；Authorization 由页面直接传入并透传。
仅监听 127.0.0.1，目标域名取自连接器配置（复用 build_cred 的解析），不能当通用代理使用。
"""
from __future__ import annotations

import http.client
import json
import os
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DATA_SCRIPTS = Path(__file__).resolve().parent.parent.parent / "timus-app-data" / "scripts"
sys.path.insert(0, str(DATA_SCRIPTS))
from build_cred import read_connector  # noqa: E402

PORT = int(os.environ.get("CSP_RELAY_PORT", "47831"))
PREFIX = "/relay/"
# 上游 nginx 空闲约 60s 就关 keep-alive 连接；复用已断的 socket 会得到
# RemoteDisconnected（write 成功、读响应时 EOF）。空闲超此值就换新连接。
IDLE_MAX = 30.0

BASE = read_connector()["base"]
PARSED = urlparse(BASE)
ALLOWED_HOST = PARSED.netloc

_local = threading.local()


def _connection() -> http.client.HTTPConnection:
    conn = getattr(_local, "conn", None)
    if conn is not None and time.time() - getattr(_local, "used", 0.0) > IDLE_MAX:
        _drop_connection()
        conn = None
    if conn is not None:
        return conn
    if PARSED.scheme == "https":
        conn = http.client.HTTPSConnection(ALLOWED_HOST, timeout=40, context=ssl.create_default_context())
    else:
        conn = http.client.HTTPConnection(ALLOWED_HOST, timeout=40)
    _local.conn = conn
    _local.used = time.time()
    return conn


def _drop_connection() -> None:
    conn = getattr(_local, "conn", None)
    _local.conn = None
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def upstream_post(path: str, body: bytes, headers: dict, retry: bool = True):
    """复用每线程一条上游连接，避免每次请求都重新做 TLS 握手。"""
    conn = _connection()
    try:
        conn.request("POST", path, body=body, headers=headers)
        resp = conn.getresponse()
        payload = resp.read()
        result = (resp.status, payload, dict(resp.getheaders()))
        _local.used = time.time()
        if resp.will_close:
            _drop_connection()
        return result
    except (http.client.HTTPException, OSError):
        _drop_connection()
        if retry:
            return upstream_post(path, body, headers, retry=False)
        raise


class RelayHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _cors(self):
        """预览面板可能来自 file://（null）、localhost 或自定义 scheme，一律回显来源。

        转发目标固定为连接器网关且必须携带页面传入的 Authorization，因此放行任意
        来源不会把网关暴露成本机通用代理。
        """
        origin = self.headers.get("Origin") or "null"
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        # Chrome 私有网络访问：来源被视为公共网络时需要显式允许访问 127.0.0.1
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        """健康检查：页面与助手都可用它确认转发器活着。"""
        if self.path in ("/", "/health"):
            self._reply(200, json.dumps({"ok": True, "target": ALLOWED_HOST, "prefix": PREFIX}).encode())
        else:
            self._reply(404, b"not found")

    def do_POST(self):
        if not self.path.startswith(PREFIX):
            self._reply(404, b"not found")
            return
        target_path = "/" + self.path[len(PREFIX):]
        if urlparse(target_path).netloc:
            self._reply(403, b"host not allowed")
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        headers = {"Content-Type": self.headers.get("Content-Type", "application/json"), "Accept": "application/json"}
        auth = self.headers.get("Authorization")
        if auth:
            headers["Authorization"] = auth
        try:
            # 只有读取类请求可重试；add / delete 重试可能造成重复写入
            retry = target_path.endswith("/page")
            status, payload, upstream_headers = upstream_post(target_path, body, headers, retry=retry)
            self._reply(status, payload, upstream_headers)
        except Exception as err:
            self._reply(502, json.dumps({"errorMessage": "relay upstream error: " + str(err)}).encode())

    def _reply(self, status, body, upstream_headers=None):
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("[csp-relay] " + (fmt % args) + "\n")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), RelayHandler)
    sys.stderr.write(f"[csp-relay] listening on http://127.0.0.1:{PORT}, target host={ALLOWED_HOST}\n")
    server.serve_forever()
