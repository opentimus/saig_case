#!/usr/bin/env python3
"""并行读取项目和任务，预填选中项目。--serve 先输出本机地址，再输出加载结果。"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

from prepare_progress import DEFAULT_APP, prepare, relay_ok
from build_progress_html import render_html, render_page
from cred_util import credential_script
from timus_config import read_connector

HERE = pathlib.Path(__file__).resolve().parent


def ensure_relay(port: int, wait: float = 8.0) -> str:
    """就绪返回 reused/started；起不来返回 failed（页面会提示只读预览）。"""
    if relay_ok(port):
        return "reused"
    env = dict(os.environ, CSP_RELAY_PORT=str(port))
    try:
        child = subprocess.Popen(
            [sys.executable, str(HERE / "csp_relay.py")], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, cwd=str(HERE),
        )
    except Exception:
        return "failed"
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if relay_ok(port, timeout=0.3):
            return "started"
        if child.poll() is not None:
            return "failed"
        time.sleep(0.08)
    return "failed"


def preview_server():
    """页面和转发器共用一个由操作系统分配的本地端口。"""
    from http.server import ThreadingHTTPServer
    import relay_core

    class Preview(relay_core.RelayHandler):
        def do_GET(self):
            resource = self.server.pages.get(self.path.split("?", 1)[0])
            if resource is None:
                return super().do_GET()
            mime, data = resource
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Preview)
    server.pages = {}
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="极速启动任务进度甘特图")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--serve", action="store_true", help="直接提供本地页面及转发服务")
    mode.add_argument("--output", help="输出 HTML 路径")
    parser.add_argument("--project", default="", help="预选项目 ID；不传则自动选中任务最多的进行中项目")
    parser.add_argument("--app", default=DEFAULT_APP)
    parser.add_argument("--relay-port", type=int, default=47832)
    parser.add_argument("--no-prefetch", action="store_true", help="不预取任务条（页面改为自己按需拉）")
    args = parser.parse_args()

    if args.serve:
        with preview_server() as server:
            args.relay_port = server.server_port
            print(json.dumps({"url": f"http://127.0.0.1:{server.server_port}/"}), flush=True)
            generate(args, server)
            server.serve_forever()
        return
    generate(args)


def generate(args, server=None):
    t0 = time.monotonic()
    app_name, payload, counts, warnings = prepare(args.app, args.project, prefetch=not args.no_prefetch)
    projects = payload["projects"]
    selected = payload["selected_project"]
    relay_state = "embedded" if server else ensure_relay(args.relay_port)
    selected_name = next((p["name"] for p in projects if p["id"] == selected), "")
    if server:
        config = read_connector()
        html = render_html(payload, args.relay_port, app_name, config)
        server.pages = {
            "/": ("text/html", html.encode()),
            "/timus-cred.js": ("application/javascript", credential_script(config, args.relay_port).encode()),
        }
        address = {"url": f"http://127.0.0.1:{server.server_port}/"}
    else:
        render_page(payload, pathlib.Path(args.output), args.relay_port, app_name)
        address = {"html": args.output}
    print(json.dumps({
        **address,
        "selected_project": selected,
        "selected_name": selected_name,
        "projects": len(projects),
        "project_task_counts": counts,
        "prefilled": counts[selected],
        "relay": relay_state,
        "relay_port": args.relay_port,
        "elapsed_s": round(time.monotonic() - t0, 2),
        "warnings": warnings,
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
