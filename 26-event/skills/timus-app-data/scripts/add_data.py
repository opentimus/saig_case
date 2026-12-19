#!/usr/bin/env python3
"""本地缓存批量添加；只写本地，不写平台。纯标准库。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from data_tool import append_pack_unlocked  # pyright: ignore[reportMissingImports, reportImplicitRelativeImport]
from errors import ToolError, emit_error  # pyright: ignore[reportImplicitRelativeImport]
from pack_lib import PackError, load_pack, pack_lock  # pyright: ignore[reportMissingImports, reportImplicitRelativeImport]

DEFAULT_PACK = Path(__file__).resolve().parents[1] / "references" / "timus-team.yaml"


def _parse_rows(items: list[str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for raw in items:
        fields: dict[str, str] = {}
        for pair in raw.split("|"):
            if "=" not in pair:
                raise PackError("字段格式应为 字段=值：{}".format(pair))
            name, value = pair.split("=", 1)
            fields[name.strip()] = value.strip()
        rows.append(fields)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="批量添加本地缓存记录（不会写入平台）")
    parser.add_argument("--pack", default=str(DEFAULT_PACK), help="语义包 YAML 路径")
    parser.add_argument("--app", required=True, help="目标应用名")
    parser.add_argument("--table", required=True, help="目标应用下的表")
    parser.add_argument("--row", dest="items", action="append", default=[],
                        metavar="字段=值|字段=值", help="一条记录；可重复多条")
    args = parser.parse_args()
    if not args.items:
        parser.error("需要 --row")

    try:
        with pack_lock(args.pack):
            pack = load_pack(args.pack, args.app, (args.table,))
            result = append_pack_unlocked(args.pack, pack, args.app, args.table, _parse_rows(args.items))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ToolError, OSError) as err:
        emit_error(err)
        sys.exit(2)


if __name__ == "__main__":
    main()
