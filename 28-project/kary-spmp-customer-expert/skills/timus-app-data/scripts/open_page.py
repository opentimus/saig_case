#!/usr/bin/env python3
"""一条命令出客户项目卡片页：语义包 → 凭证 → 页面 → 转发器 → 自检。不写平台。

stdout 一行 JSON：{ok, page, cred, relay_state, checks, timings_ms, ...}；
ok=false 时带 error，按文案判断，不重试。
"""
from __future__ import annotations

import argparse
import hashlib
import html
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_cred import DEFAULT_PORT, cred_text, read_connector  # noqa: E402
from pack_lib import (  # noqa: E402
    PackError, field_options, field_type, load_pack, platform_table, role_field,
)

APP = "03.SPMP.TIMUS"
CUSTOMER, PROJECT, CHANNEL, UNIT = "客户关系", "签约项目", "合作渠道", "组织单元"
PACK = HERE.parent / "references" / "timus-team.yaml"
TEMPLATE = HERE.parents[1] / "customer-project-cards" / "assets" / "customer-project.html.tpl"
RELAY = HERE / "csp_relay.py"
KEEP = 3
PAGE_SIZE, MAX_RECORDS = 100, 1000


class BuildError(Exception):
    pass


def _roles(pack: dict[str, Any], table: str, roles: tuple[str, ...]) -> dict[str, str]:
    out = {}
    for role in roles:
        name = role_field(pack, APP, table, role, required=False)
        if name:
            out[role] = name
    return out


def _readonly(pack: dict[str, Any], table: str, roles: tuple[str, ...]) -> list[str]:
    """无类型或 @read_only（AutoNumber / Lookup / User）的字段不可写，模板据此禁用输入。"""
    out = []
    for role in roles:
        kind = field_type(pack, APP, table, role)
        if not kind or kind.endswith("@read_only"):
            out.append(role)
    return out


def payload(title: str) -> dict[str, Any]:
    pack = load_pack(str(PACK), APP, (CUSTOMER, PROJECT, CHANNEL, UNIT))
    cf = _roles(pack, CUSTOMER, ("customer_id", "customer", "contact", "channel_id", "channel", "status", "note"))
    pf = _roles(pack, PROJECT, ("project_id", "project", "status", "customer_id", "unit_id", "unit", "note"))
    if not cf.get("customer_id") or not cf.get("customer"):
        raise BuildError("语义包缺少客户关系的 customer_id / customer 角色")
    if not pf.get("customer_id") or not pf.get("project"):
        raise BuildError("语义包缺少签约项目的 customer_id / project 角色")
    cu_status = field_options(pack, APP, CUSTOMER, "status")
    pj_status = field_options(pack, APP, PROJECT, "status")
    return {
        "title": title, "subtitle": "",
        "cards": {
            "app_name": str(pack["apps"][APP]["team_code"]),
            "customer": {"table": platform_table(pack, APP, CUSTOMER), "fields": cf},
            "project": {"table": platform_table(pack, APP, PROJECT), "fields": pf},
            "channel": {"table": platform_table(pack, APP, CHANNEL),
                        "fields": _roles(pack, CHANNEL, ("channel_id", "channel", "contact", "note"))},
            "unit": {"table": platform_table(pack, APP, UNIT), "fields": _roles(pack, UNIT, ("unit_id", "unit"))},
            "statuses": {"customer": cu_status, "project": pj_status},
            "readonly": {
                "customer": _readonly(pack, CUSTOMER, ("customer_id", "channel", "note")),
                "project": _readonly(pack, PROJECT, ("project_id", "customer_id", "unit_id", "note")),
            },
            "defaults": {"project_status": (pj_status or [""])[0]},
            "page_size": PAGE_SIZE, "max_records": MAX_RECORDS,
        },
    }


def render(data: dict[str, Any]) -> str:
    """payload → 页面文本，不落盘。"""
    text = TEMPLATE.read_text(encoding="utf-8")
    if "__TITLE__" not in text or "__DATA_JSON__" not in text:
        raise BuildError("模板缺少 __TITLE__ 或 __DATA_JSON__ 占位符")
    body = (json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    values = {"__TITLE__": html.escape(data["title"]), "__DATA_JSON__": body}
    return re.sub(r"__TITLE__|__DATA_JSON__", lambda m: values[m[0]], text)


def check_dir(out_dir: Path, page_name: str) -> tuple[Path, Path]:
    """预检目录：位置合法、不在 git 仓库内。返回 (页面, 凭证) 目标路径，不写盘。"""
    roots = (HERE.parents[2], Path.cwd().resolve(), Path.home().resolve(), Path(tempfile.gettempdir()).resolve())
    if not any(out_dir.is_relative_to(root) for root in roots):
        raise BuildError("输出目录须在主目录 / 项目目录 / 当前目录 / 临时目录内：{}".format(out_dir))
    root = next((p for p in (out_dir, *out_dir.parents) if (p / ".git").exists()), None)
    if root is not None:
        raise BuildError("输出目录在 git 仓库内（{}），凭证可能被提交；改用默认临时目录".format(root))
    return out_dir / page_name, out_dir / "timus-cred.js"


def relay_ready(port: int, target: str) -> bool:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        info = json.loads(response.read(4096))
        if (response.status != 200 or not isinstance(info, dict) or info.get("ok") is not True
                or info.get("port") != port or info.get("target") != target):
            raise BuildError(f"转发端口 {port} 已被其他服务或网关占用")
        return True
    except ConnectionRefusedError:
        return False
    except (http.client.HTTPException, ValueError) as err:
        raise BuildError(f"转发端口 {port} 响应异常") from err
    finally:
        conn.close()


def ensure_relay(port: int, target: str, wait: float = 2.0) -> str:
    if not 1 <= port <= 65535:
        raise BuildError("转发端口须为 1–65535")
    if relay_ready(port, target):
        return "running"
    log = Path(tempfile.gettempdir()) / "timus-csp-relay.log"
    with log.open("ab") as sink:
        subprocess.Popen([sys.executable, str(RELAY)], stdout=sink, stderr=sink,
                         env={**os.environ, "CSP_RELAY_PORT": str(port)},
                         stdin=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if relay_ready(port, target):
            return "started"
        time.sleep(0.02)
    raise BuildError(f"转发器启动失败，请检查端口 {port}")


def write_atomic(path: Path, text: str) -> None:
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False)
    try:
        with tmp:
            tmp.write(text)
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def prune(out_dir: Path) -> None:
    """同目录只留最近 KEEP 份页面，避免临时目录堆积。"""
    pages = sorted((p for p in out_dir.glob("customer-*.html")
                    if re.fullmatch(r"customer-[0-9a-f]{8}\.html", p.name) and not p.is_symlink()),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    for old in pages[KEEP:]:
        old.unlink(missing_ok=True)


def build(out_dir: Path, port: int, title: str) -> dict[str, Any]:
    start = time.perf_counter()
    marks: dict[str, int] = {}

    def lap(name: str) -> None:
        marks[name] = int((time.perf_counter() - start) * 1000)

    data = payload(title)
    page_text = render(data)
    lap("render")

    out_dir = out_dir.expanduser().resolve()
    name = "customer-{}.html".format(hashlib.sha1(page_text.encode("utf-8")).hexdigest()[:8])
    page_path, cred_path = check_dir(out_dir, name)
    config = read_connector()
    body = cred_text(port, config)
    lap("preflight")
    relay_state = ensure_relay(port, urlparse(config["base"]).netloc)
    lap("relay")

    out_dir.mkdir(parents=True, exist_ok=True)
    write_atomic(page_path, page_text)
    write_atomic(cred_path, body)
    prune(out_dir)
    lap("write")

    checks = {"page": page_path.exists() and page_path.stat().st_size > 1024,
              "cred": cred_path.exists() and cred_path.stat().st_size > 100,
              "relay": True}
    marks["total"] = int((time.perf_counter() - start) * 1000)
    return {
        "ok": all(checks.values()),
        "page": str(page_path),
        "cred": str(cred_path),
        "relay_state": relay_state,
        "checks": checks,
        "app_name": data["cards"]["app_name"],
        "customer_table": data["cards"]["customer"]["table"],
        "project_table": data["cards"]["project"]["table"],
        "customer_statuses": data["cards"]["statuses"]["customer"],
        "project_statuses": data["cards"]["statuses"]["project"],
        "timings_ms": marks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="出客户项目卡片页（不写平台）")
    parser.add_argument("command", choices=("customer",), help="页面类型")
    parser.add_argument("--dir", default=str(Path(tempfile.gettempdir()) / "timus-pages"),
                        help="输出目录，默认系统临时目录/timus-pages（勿放 git 仓库）")
    parser.add_argument("--title", default="渠道与客户")
    parser.add_argument("--relay-port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--serve", action="store_true", help="启动或复用本机预览，返回 url")
    args = parser.parse_args()

    try:
        start = time.perf_counter()
        if args.serve:
            import preview
            if Path(args.dir).expanduser().resolve() != preview.ROOT:
                raise BuildError("--serve 仅支持默认临时目录")
        result = build(Path(args.dir), args.relay_port, args.title)
        if args.serve and result["ok"]:
            url = preview.launch(result["page"])
            result = {"ok": True, "url": url, "relay_state": result["relay_state"],
                      "ready_ms": round((time.perf_counter() - start) * 1000)}
        elif not result["ok"]:
            result["error"] = "自检失败：" + ", ".join(k for k, v in result["checks"].items() if not v)
    except (BuildError, PackError, ValueError, OSError, KeyError, json.JSONDecodeError) as err:
        print(json.dumps({"ok": False, "error": str(err)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    sys.exit(main())
