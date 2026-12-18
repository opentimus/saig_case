#!/usr/bin/env python3
"""本机网关（csp_relay）：同源托管页面 + 把 /relay/* 转发到网关。

为什么需要它：WorkBuddy 预览面板的静态副本带
`Content-Security-Policy: connect-src 'self' http://127.0.0.1:*`，页面直连
admin.aoaerp.com 会被拦掉。本服务把页面与转发端点放在同一个 127.0.0.1 端口上，
页面请求 `/relay` + 网关路径即为同源请求，既不触发 CSP，也不需要 CORS 预检。

安全约定：
- 只转发到启动时解析出的唯一上游主机，路径拼接后若 netloc 变化直接 400；
- 只透传 Authorization / Content-Type / Accept / X-Request-Id，不落盘、不进日志；
- 不跟随上游重定向（避免被跳到别的域）；
- 只绑定 127.0.0.1，不监听 0.0.0.0；
- 启动后把 `relay` 地址回写同目录 timus-cred.js（600），端口顺延时页面也不会打错地址。

用法：
    python3 scripts/csp_relay.py --dir <页面目录> [--port 8801] \
        [--upstream https://admin.aoaerp.com] [--no-sync-cred]
输出一行 JSON：{"url","port","dir","upstream","relay","cred"}
"""
from __future__ import annotations

import argparse
import errno
import json
import os
import re
import secrets
import socket
import stat
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

RELAY_PREFIX = "/relay"
FORWARD_HEADERS = {"authorization", "content-type", "accept", "x-request-id"}
TIMEOUT = 45
ENV_FILE = Path.home() / ".workbuddy/mcp-servers/timus-runtime-connector/.env.local"
MCP_FILE = Path.home() / ".workbuddy/mcp.json"
JS_STRING = r'"(?:[^"\\]|\\.)*"'


class NoRedirect(urlrequest.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


OPENER = urlrequest.build_opener(NoRedirect)


def _js_value(text: str, key: str) -> str:
    match = re.search(r"\b{}\s*:\s*({})".format(key, JS_STRING), text)
    if not match:
        return ""
    try:
        return str(json.loads(match.group(1))).strip()
    except json.JSONDecodeError:
        return ""


def upstream_from_cred(directory: Path) -> str:
    cred = directory / "timus-cred.js"
    if not cred.exists():
        return ""
    try:
        return _js_value(cred.read_text(encoding="utf-8"), "apiBase")
    except OSError:
        return ""


def upstream_from_env() -> str:
    base = str(os.environ.get("API_BASE_URL") or "").strip()
    if base:
        return base
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("API_BASE_URL="):
                value = line.split("=", 1)[1].strip().strip('"').strip("'")
                if value:
                    return value
    if MCP_FILE.exists():
        try:
            servers = json.loads(MCP_FILE.read_text(encoding="utf-8")).get("mcpServers", {})
            value = str(servers.get("timus-runtime", {}).get("env", {}).get("API_BASE_URL") or "").strip()
            if value:
                return value
        except (OSError, json.JSONDecodeError):
            pass
    return ""


def sync_cred(directory: Path, port: int) -> str | None:
    """把本机 relay 地址写回同目录 timus-cred.js，保留原 apiBase / token。"""
    cred = directory / "timus-cred.js"
    if not cred.exists():
        return None
    try:
        text = cred.read_text(encoding="utf-8")
    except OSError:
        return None
    api_base = _js_value(text, "apiBase")
    token = _js_value(text, "token")
    if not api_base or not token:
        return None
    relay = "http://127.0.0.1:{}/relay".format(port)
    content = (
        "/* timus-cred.js —— 本机凭证文件，请勿分享 / 勿上传任何仓库或网盘。\n"
        "   由 csp_relay.py 回写 relay 地址（端口 {}）；删除本文件后页面自动降为只读预览。*/\n".format(port)
        + "window.__TIMUS_CRED__ = {\n"
        + "  apiBase: {},\n".format(json.dumps(api_base))
        + "  token: {},\n".format(json.dumps(token))
        + "  relay: {}\n".format(json.dumps(relay))
        + "};\n"
    )
    cred.write_text(content, encoding="utf-8")
    os.chmod(cred, stat.S_IRUSR | stat.S_IWUSR)
    return relay


class RelayHandler(SimpleHTTPRequestHandler):
    """静态文件 + /relay 转发；响应不带 CSP，显式 no-store。"""

    instance = secrets.token_hex(16)
    upstream = ""
    upstream_netloc = ""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        if self.path.startswith(RELAY_PREFIX):
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Accept")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass

    # ---------- 工具 ----------
    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _pipe(self, code: int, ctype: str, payload: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype or "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _forward(self) -> None:
        target = self.path[len(RELAY_PREFIX):] or "/"
        if not target.startswith("/"):
            target = "/" + target
        url = self.upstream.rstrip("/") + target
        parts = urlparse.urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.netloc.lower() != self.upstream_netloc:
            self._json(400, {"error": "upstream_mismatch", "detail": "只允许转发到 {}".format(self.upstream_netloc)})
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() in FORWARD_HEADERS}
        req = urlrequest.Request(url, data=body, headers=headers, method=self.command)
        try:
            with OPENER.open(req, timeout=TIMEOUT) as resp:
                self._pipe(resp.status, resp.headers.get("Content-Type") or "", resp.read())
        except urlerror.HTTPError as err:
            self._pipe(err.code, err.headers.get("Content-Type") or "", err.read())
        except (urlerror.URLError, socket.timeout, TimeoutError) as err:
            self._json(502, {"error": "upstream_unreachable", "detail": str(err)})

    # ---------- 路由 ----------
    def do_POST(self):
        if self.path.startswith(RELAY_PREFIX):
            self._forward()
        else:
            self._json(404, {"error": "not_found"})

    def do_GET(self):
        if self.path == "/health":
            return self._json(200, {"instance": self.instance})
        if self.path.startswith(RELAY_PREFIX):
            self._forward()
        else:
            super().do_GET()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as err:
            if err.errno in (errno.EADDRINUSE, errno.EACCES):
                return True
            raise
    return False


def pick_port(preferred: int, tries: int = 20) -> int:
    for offset in range(tries):
        candidate = preferred + offset
        if not port_in_use(candidate):
            return candidate
    raise SystemExit("端口 {}-{} 都被占用，请用 --port 指定".format(preferred, preferred + tries - 1))


def main() -> int:
    parser = argparse.ArgumentParser(description="本机网关：静态页面 + /relay 转发（只绑 127.0.0.1）")
    parser.add_argument("--dir", default=".", help="页面所在目录")
    parser.add_argument("--port", type=int, default=8801, help="首选端口，占用时自动顺延")
    parser.add_argument("--upstream", default="", help="网关地址，默认从 timus-cred.js / 连接器配置解析")
    parser.add_argument("--no-sync-cred", action="store_true", help="不回写 timus-cred.js 的 relay 地址")
    args = parser.parse_args()

    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit("目录不存在：{}".format(root))

    upstream = (args.upstream or upstream_from_cred(root) or upstream_from_env()).strip()
    if not upstream:
        raise SystemExit("未解析到网关地址：请用 --upstream 指定，或在同目录放 timus-cred.js")
    if not upstream.startswith(("http://", "https://")):
        raise SystemExit("网关地址须带协议：{}".format(upstream))
    netloc = urlparse.urlsplit(upstream).netloc.lower()
    if not netloc:
        raise SystemExit("网关地址无法解析主机：{}".format(upstream))

    port = pick_port(args.port)
    RelayHandler.upstream = upstream.rstrip("/")
    RelayHandler.upstream_netloc = netloc

    server = ThreadingHTTPServer(("127.0.0.1", port), partial(RelayHandler, directory=str(root)))
    server.daemon_threads = True

    relay = "http://127.0.0.1:{}/relay".format(port)
    cred = None if args.no_sync_cred else sync_cred(root, port)
    print(json.dumps({
        "url": "http://127.0.0.1:{}/".format(port),
        "port": port,
        "instance": RelayHandler.instance,
        "dir": str(root),
        "upstream": RelayHandler.upstream,
        "relay": relay,
        "cred": cred,
    }, ensure_ascii=False), flush=True)
    sys.stderr.write("[csp-relay] {} -> {} (upstream {})\n".format(
        "http://127.0.0.1:{}".format(port), root, RelayHandler.upstream))
    sys.stderr.flush()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
