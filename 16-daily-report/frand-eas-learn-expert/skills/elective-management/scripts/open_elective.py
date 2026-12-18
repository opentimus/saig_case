#!/usr/bin/env python3
"""选修页一条命令：build_elective → build_cred → 确保 csp_relay 在跑。

relay 端口：同一页面目录会记住上次端口并复用；端口被别的东西占着就换空闲端口，
否则页面凭证里的 relay 地址会指向别人的服务。
stdout 输出 {"page","dir","student_id","relay","relay_started"}；下游失败转发 stderr 并退出 2。

用法：
  open_elective.py [--out <目录>] [--name elective.html] [--student-id TXS-007] [--relay-port 0] [--force]
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import socket
import sys
import time
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_SCRIPTS = HERE.parent.parent / "timus-app-data" / "scripts"
sys.path.insert(0, str(DATA_SCRIPTS))

from build_cred import read_connector, write_cred
from build_elective import build_page, DEFAULT_PACK, TEMPLATE
from errors import ToolError, emit_error

RELAY = HERE / "csp_relay.py"


def health(port: int) -> dict:
    if not 0 < port <= 65535:
        return {}
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.25)
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        info = json.loads(response.read(4096))
        return info if response.status == 200 and isinstance(info, dict) else {}
    except (http.client.HTTPException, OSError, ValueError):
        return {}
    finally:
        conn.close()


def ours(port: int, host: str) -> bool:
    """只认本插件起的 relay：其它服务也可能回 200，端口对但 target 不对就是别人的。"""
    info = health(port)
    return info.get("prefix") == "/relay/" and info.get("target") == host


def pick_port(out_dir: Path, wanted: int, host: str) -> tuple[int, bool]:
    if wanted:
        if ours(wanted, host):
            return wanted, True
        with socket.socket() as sock:
            sock.settimeout(0.3)
            if sock.connect_ex(("127.0.0.1", wanted)) == 0:
                raise SystemExit("127.0.0.1:{} 被其他服务占用（{}）；去掉 --relay-port 自动选端口重跑。"
                                 .format(wanted, health(wanted)))
        return wanted, False
    try:
        port = int((out_dir / "csp-relay.port").read_text(encoding="utf-8").strip())
        if ours(port, host):
            return port, True
    except (OSError, ValueError):
        pass
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1]), False


def start_relay(port: int, out_dir: Path, host: str) -> None:
    import subprocess

    with (out_dir / "csp-relay.log").open("ab") as handle:
        subprocess.Popen([sys.executable, str(RELAY)], stdin=subprocess.DEVNULL,
                         stdout=handle, stderr=handle, start_new_session=True,
                         env={**os.environ, "CSP_RELAY_PORT": str(port)})
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if ours(port, host):
            (out_dir / "csp-relay.port").write_text(str(port), encoding="utf-8")
            return
        time.sleep(0.015)
    raise SystemExit("relay 未能在 127.0.0.1:{} 启动，见 {}".format(port, out_dir / "csp-relay.log"))


def main() -> int:
    parser = argparse.ArgumentParser(description="生成选修页 + 凭证 + 启动 relay")
    parser.add_argument("--out", default=None, help="页面输出目录（须在项目目录 / 当前目录 / 临时目录内）")
    parser.add_argument("--name", default="elective.html", help="页面文件名")
    parser.add_argument("--student-id", default="", help="覆盖语义包 meta.student_id")
    parser.add_argument("--relay-port", type=int, default=0, help="本机转发器端口，0 = 复用或自动选空闲")
    parser.add_argument("--pack", default=DEFAULT_PACK, help="语义包路径，默认 timus-app-data/references/timus-team.yaml")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的页面与凭证")
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "timus-app-data" / "scripts"))
    from task_log import run_step
    return run_step("启动选课页面", execute, args, parser)


def execute(args, parser):

    if not 0 <= args.relay_port <= 65535:
        parser.error("--relay-port 范围为 0–65535")
    if Path(args.name).name != args.name or not args.name.endswith(".html"):
        parser.error("--name 须为目录内的 .html 文件名")
    if args.out is None:
        directory = Path(tempfile.gettempdir()) / f"frand-elective-{os.getuid()}"
        directory.mkdir(mode=0o700, exist_ok=True)
        if directory.is_symlink() or directory.stat().st_uid != os.getuid() or directory.stat().st_mode & 0o077:
            raise SystemExit("默认目录权限不安全，请指定 --out")
        args.out = directory
        args.force = True
    args.template = TEMPLATE
    args.global_class_id = "TBJ-001"
    config = read_connector()
    host = config["base"].split("://", 1)[-1].split("/")[0]
    try:
        info = build_page(args)
        out_dir = Path(info["dir"])
        port, reused = pick_port(out_dir, args.relay_port, host)
        write_cred(out_dir, port, args.force, config)
        if not reused:
            start_relay(port, out_dir, host)
    except (ToolError, OSError, KeyError) as err:
        emit_error(err)
        return 2

    print(json.dumps({
        **info,
        "relay": "http://127.0.0.1:{}/relay".format(port),
        "relay_started": not reused,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
