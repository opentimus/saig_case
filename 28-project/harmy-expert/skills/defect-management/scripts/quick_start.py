#!/usr/bin/env python3
"""生成缺陷看板，--serve 同时启动本机服务并输出 URL。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_SCRIPTS = HERE.parent.parent / "timus-app-data" / "scripts"
sys.path.insert(0, str(DATA_SCRIPTS))
from build_page import BuildError, PackError, build_page

DEFAULT_DIR = str(Path(tempfile.gettempdir()) / "harmy-defect-board")
PAGE_NAME = "缺陷管理.html"


def _in_git(path: Path) -> bool:
    p = path.expanduser().resolve()
    return any((parent / ".git").exists() for parent in (p, *p.parents))


def board_server(directory: Path, with_cred: bool):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import unquote, urlsplit

    files = {"/" + PAGE_NAME: ("text/html", directory / PAGE_NAME)}
    if with_cred:
        files["/timus-cred.js"] = ("application/javascript", directory / "timus-cred.js")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = unquote(urlsplit(self.path).path)
            if (self.headers.get("Host") != "127.0.0.1:%d" % self.server.server_port
                    or route not in files):
                self.send_error(404)
                return
            mime, path = files[route]
            try:
                data = path.read_bytes()
            except OSError:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def main() -> int:
    ap = argparse.ArgumentParser(description="缺陷管理看板极速启动")
    ap.add_argument("--dir", default=DEFAULT_DIR, help="输出目录，默认 %s" % DEFAULT_DIR)
    ap.add_argument("--no-cred", action="store_true", help="不写 timus-cred.js（页面只读）")
    ap.add_argument("--title", default="缺陷管理看板")
    ap.add_argument("--force", action="store_true", help="允许覆盖已存在的页面与凭证")
    ap.add_argument("--serve", action="store_true", help="生成后启动本机服务并输出 url")
    args = ap.parse_args()

    out_dir = Path(args.dir).expanduser().resolve()
    if not args.force and _in_git(out_dir):
        print(json.dumps({"ok": False, "error": "输出目录位于 git 仓库内，凭证可能被提交；换目录或用默认 %s" % DEFAULT_DIR}, ensure_ascii=False), file=sys.stderr)
        return 2
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        os.chdir(out_dir)  # 自定义目录作为渲染器的输出根目录
        info = build_page(PAGE_NAME, args.title, cred=not args.no_cred, force=True)
    except (BuildError, PackError, OSError, KeyError, SystemExit) as err:
        print(json.dumps({"ok": False, "error": str(err)}, ensure_ascii=False), file=sys.stderr)
        return 2

    cred = (info.get("cred") or {}).get("cred", "")
    result = {"ok": True, "html": info["output"],
              "cred": cred, "dir": str(out_dir)}
    if args.serve:
        from urllib.parse import quote
        with board_server(out_dir, bool(cred)) as server:
            result["url"] = "http://127.0.0.1:%d/%s" % (server.server_port, quote(PAGE_NAME))
            print(json.dumps(result, ensure_ascii=False), flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    else:
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
