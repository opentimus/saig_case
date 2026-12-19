#!/usr/bin/env python3
"""预览面板 CSP 转发器：只把请求原样转发到连接器配置的网关域名。

不持有、不读取、不缓存任何令牌；Authorization 由页面直接传入并透传。
仅监听 127.0.0.1，目标域名取自连接器配置（复用 build_cred 的解析），不能当通用代理使用。
"""
from __future__ import annotations

import http.client
import json
import os
import re
import ssl
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DATA_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(DATA_SCRIPTS))
from build_cred import DEFAULT_PORT, read_connector  # noqa: E402

PORT = int(os.environ.get("CSP_RELAY_PORT", str(DEFAULT_PORT)))
PREFIX = "/relay/"
LOCAL_ORIGIN = re.compile(r"https?://(?:127\.0\.0\.1|localhost)(?::[0-9]+)?")

BASE = read_connector()["base"]
PARSED = urlparse(BASE)
ALLOWED_HOST = PARSED.netloc

_local = threading.local()


def _connection() -> http.client.HTTPConnection:
    conn = getattr(_local, "conn", None)
    if conn is not None:
        return conn
    if PARSED.scheme == "https":
        conn = http.client.HTTPSConnection(ALLOWED_HOST, timeout=40, context=ssl.create_default_context())
    else:
        conn = http.client.HTTPConnection(ALLOWED_HOST, timeout=40)
    _local.conn = conn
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
        status = resp.status
        if resp.will_close:
            _drop_connection()
        return status, payload
    except (http.client.HTTPException, OSError):
        _drop_connection()
        if retry and urlparse(path).path == "/api/lowcode/normal/dify/app/table/record/page":
            return upstream_post(path, body, headers, retry=False)
        raise


class RelayHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _cors(self):
        """只给本机页面（file:// 的 null 与 localhost）放行，其他站点不给读响应。"""
        origin = self.headers.get("Origin") or ""
        if origin == "null" or LOCAL_ORIGIN.fullmatch(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")

    def do_GET(self):
        """自检端点：只看转发器是否活着与目标域名，不回显任何令牌。"""
        if self.path.rstrip("/") not in ("/health", PREFIX.rstrip("/") + "/health"):
            self._reply(404, b'{"ok":false}')
            return
        self._reply(200, json.dumps({
            "ok": True, "port": PORT, "target": ALLOWED_HOST,
        }, ensure_ascii=False).encode())

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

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
            status, payload = upstream_post(target_path, body, headers)
            self._reply(status, payload)
        except Exception as err:
            self._reply(502, json.dumps({"errorMessage": "relay upstream error: " + str(err)}).encode())

    def _reply(self, status, body):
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
