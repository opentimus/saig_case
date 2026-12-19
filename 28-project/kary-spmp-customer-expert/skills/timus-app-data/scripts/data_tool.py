#!/usr/bin/env python3
"""语义包解析：把表名 / 字段名解析成平台参数，并列出记录数。只读，不写平台。纯标准库。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from errors import ToolError, emit_error
from pack_lib import (
    PackError, is_placeholder, load_pack, platform_field, platform_table,
    resolve_app, resolve_field, resolve_table,
)

SKILL = Path(__file__).resolve().parents[1]
DEFAULT_PACK = SKILL / "references" / "timus-team.yaml"


def ensure_platform_ready(pack: dict[str, Any], app: str, table: str = "",
                          values: tuple[str, ...] = (), allow_demo: bool = False) -> None:
    """占位 / 示例编码一律拒绝作为平台参数。"""
    item = pack["apps"][app]
    checks = [("应用名", app), ("app_name", str(item.get("team_code") or ""))]
    if table:
        checks.append(("table_id", str(item["tables"][table].get("id") or "")))
    checks.extend(("platform_value", value) for value in values)
    bad = ["{}={}".format(label, value) for label, value in checks if is_placeholder(value)]
    if bad and not allow_demo:
        raise PackError("语义包仍为示例配置（{}），禁止作为平台参数；"
                        "请替换为真实编码，或加 --allow-demo 仅做本地解析".format("、".join(bad)))


def _resolve(pack_path: str, app: str, table: str, name: str, kind: str, allow_demo: bool) -> dict[str, Any]:
    token = table or name
    if not token:
        raise PackError("resolve 需要 --table 或 --name")
    pack = load_pack(pack_path, app, (token,))
    a = resolve_app(pack, app)
    t = resolve_table(pack, a, token)
    app_name = str(pack["apps"][a]["team_code"])
    if kind == "table":
        table_name = platform_table(pack, a, t)
        fields = {field: platform_field(pack, a, t, field) for field in pack["apps"][a]["fields"][t]}
        ensure_platform_ready(pack, a, t, (table_name, *fields.values()), allow_demo)
        return {"app_name": app_name, "table_name": table_name, "fields": fields}
    field = resolve_field(pack, a, t, name)
    field_name = platform_field(pack, a, t, field)
    ensure_platform_ready(pack, a, t, (field_name,), allow_demo)
    return {"app_name": app_name, "table_name": platform_table(pack, a, t),
            "field": field, "platform_field": field_name}


def main() -> None:
    parser = argparse.ArgumentParser(description="语义包解析（resolve / list）")
    parser.add_argument("--pack", default=str(DEFAULT_PACK), help="语义包 YAML 路径")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="列出应用与各表记录数")
    p.add_argument("--app", default="", help="只列该应用")

    p = sub.add_parser("resolve", help="解析名称到平台参数")
    p.add_argument("kind", choices=("table", "field"))
    p.add_argument("--app", required=True)
    p.add_argument("--table", default="", help="表名；kind=field 时必填")
    p.add_argument("--name", default="", help="字段名；kind=table 时用作表名的备用写法")
    p.add_argument("--allow-demo", action="store_true", help="允许解析示例占位配置（仅本地查看，不可作为平台参数）")

    args = parser.parse_args()

    try:
        if args.command == "list":
            pack = load_pack(args.pack, args.app)
            app = resolve_app(pack, args.app) if args.app else ""
            items = ({app: pack["apps"][app]} if app else pack["apps"])
            payload = [
                {"app": name, "tables": [
                    {"name": table, "records": len(item["records"].get(table, {}))}
                    for table in item["tables"]
                ]}
                for name, item in items.items()
            ]
            print(json.dumps({"apps": payload}, ensure_ascii=False, indent=2))
            return

        if args.kind == "field" and not args.table:
            raise PackError("resolve field 需要 --table")
        print(json.dumps(_resolve(args.pack, args.app, args.table, args.name, args.kind, args.allow_demo),
                         ensure_ascii=False, indent=2))
    except (ToolError, OSError) as err:
        emit_error(err)
        sys.exit(2)


if __name__ == "__main__":
    main()
