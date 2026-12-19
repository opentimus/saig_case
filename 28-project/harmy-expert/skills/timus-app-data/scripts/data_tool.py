#!/usr/bin/env python3
"""语义包数据维护：查 / 改 / 删 / 解析 / 列表；仅操作本地缓存，平台写入走连接器 MCP。纯标准库。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from errors import ToolError, emit_error
from pack_lib import (  # pyright: ignore[reportMissingImports]
    PackError, atomic_write, dump_pack, is_placeholder, load_pack, pack_lock,
    platform_field, platform_table, resolve_app, resolve_field, resolve_table,
    validate_value,
)

SKILL = Path(__file__).resolve().parents[1]
DEFAULT_PACK = SKILL / "references" / "timus-team.yaml"


def _records(pack: dict[str, Any], app: str, table: str) -> dict[str, Any]:
    return pack["apps"][app]["records"].get(table, {})


def ensure_platform_ready(pack: dict[str, Any], app: str) -> None:
    """占位 / 示例编码拒绝作为写入目标。"""
    item = pack["apps"][app]
    checks = [("应用名", app), ("app_name", str(item.get("team_code") or ""))]
    if any(is_placeholder(value) for _, value in checks):
        raise PackError("语义包仍为示例配置，禁止写入本地缓存；请替换真实编码")


def _conditions(raws: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for raw in raws:
        if "=" not in raw:
            raise PackError("--where 格式应为 字段=值：{}".format(raw))
        name, value = raw.split("=", 1)
        out.append((name.strip(), value.strip()))
    return out


def _validate_type(field_type: str, value: str, field: str) -> None:
    kind = field_type.split("@", 1)[0]
    if kind == "Number":
        try:
            Decimal(value)
        except (InvalidOperation, ValueError):
            raise PackError("字段 {} 的值 {} 不是有效数值".format(field, value))
    elif kind == "DateTime":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value):
            raise PackError("字段 {} 的值 {} 应为 YYYY-MM-DD HH:mm:ss".format(field, value))


def _writable_field(pack: dict[str, Any], app: str, table: str, name: str) -> str:
    """解析字段别名并拒绝只读字段。"""
    canonical = resolve_field(pack, app, table, name)
    spec = pack["apps"][app]["fields"][table][canonical]
    if str(spec.get("type", "")).endswith("@read_only"):
        raise PackError("字段 {} 为只读，不可写入".format(canonical))
    return canonical


def query(pack: dict[str, Any], app: str, table: str, where: list[str], fields: list[str]) -> list[dict[str, Any]]:
    a = resolve_app(pack, app)
    t = resolve_table(pack, a, table)
    conditions = [(resolve_field(pack, a, t, name), value) for name, value in _conditions(where)]
    selected = [resolve_field(pack, a, t, name) for name in fields] or None
    result: list[dict[str, Any]] = []
    for record_id, row in _records(pack, a, t).items():
        if all(row.get(name) == value for name, value in conditions):
            picked = {key: row[key] for key in selected if key in row} if selected else dict(row)
            result.append({"record_id": record_id, "fields": picked})
    return result


def _locate_record(rows: dict[str, Any], conditions: list[tuple[str, str]]) -> str:
    hits = [rid for rid, row in rows.items() if all(row.get(name) == value for name, value in conditions)]
    if not hits:
        raise PackError("未找到匹配记录")
    if len(hits) > 1:
        raise PackError("匹配到 {} 条记录，请补条件或给 --record".format(len(hits)))
    return hits[0]


def mutate_unlocked(path: str, pack: dict[str, Any], app: str, table: str, record: str, sets: list[str], delete: bool, where: list[str]) -> dict[str, Any]:
    a = resolve_app(pack, app)
    t = resolve_table(pack, a, table)
    ensure_platform_ready(pack, a)
    rows = _records(pack, a, t)
    if not record:
        conditions = [(resolve_field(pack, a, t, name), value) for name, value in _conditions(where)]
        record = _locate_record(rows, conditions)
    elif record not in rows:
        raise PackError("应用 {} 的表 {} 中不存在记录：{}。可用记录：{}".format(a, t, record, ", ".join(rows)))

    changes: dict[str, str] = {}
    if not delete:
        for raw in sets:
            if "=" not in raw:
                raise PackError("--set 格式应为 字段=值：{}".format(raw))
            name, value = raw.split("=", 1)
            canonical = _writable_field(pack, a, t, name.strip())
            if canonical not in rows[record]:
                raise PackError("记录 {} 中没有字段 {}，不可新增字段".format(record, canonical))
            text = validate_value(value)
            _validate_type(str(pack["apps"][a]["fields"][t][canonical].get("type", "")), text, canonical)
            changes[canonical] = text

    if delete:
        del rows[record]
    else:
        rows[record].update(changes)
    atomic_write(path, dump_pack(pack))
    return {"app": a, "table": t, "record": record, "deleted": delete, "changed": changes}


def _next_ids(existing: dict[str, Any], count: int) -> list[str]:
    suffixes = (int(m[1]) for name in existing if (m := re.search(r"(\d+)$", name)))
    start = max(suffixes, default=0) + 1
    return [f"rec{n:03d}" for n in range(start, start + count)]


def append_pack_unlocked(path: str, pack: dict[str, Any], app: str, table: str, rows: list[dict[str, str]]) -> dict[str, Any]:
    a = resolve_app(pack, app)
    t = resolve_table(pack, a, table)
    ensure_platform_ready(pack, a)
    cleaned: list[dict[str, str]] = []
    for row in rows:
        item: dict[str, str] = {}
        for name, value in row.items():
            canonical = _writable_field(pack, a, t, name)
            text = validate_value(value)
            _validate_type(str(pack["apps"][a]["fields"][t][canonical].get("type", "")), text, canonical)
            item[canonical] = text
        cleaned.append(item)
    target = pack["apps"][a]["records"].setdefault(t, {})
    ids = _next_ids(target, len(cleaned))
    for record_id, fields in zip(ids, cleaned):
        target[record_id] = fields
    atomic_write(path, dump_pack(pack))
    return {"app": a, "table": t, "added": len(cleaned),
            "localRecordIds": ids, "platformWritten": False}


def _resolve(pack_path: str, app: str, table: str, name: str, kind: str) -> dict[str, Any]:
    """把应用 / 表 / 字段解析成平台参数；只读，不写缓存。"""
    token = table or name
    if not token:
        raise PackError("resolve 需要 --table 或 --name")
    pack = load_pack(pack_path, app, (token,))
    a = resolve_app(pack, app)
    t = resolve_table(pack, a, token)
    app_name = str(pack["apps"][a]["team_code"])
    ensure_platform_ready(pack, a)
    table_name = platform_table(pack, a, t)

    def check(*values: str) -> None:
        for value in values:
            if is_placeholder(value):
                raise PackError("平台参数仍为示例占位符，禁止作为写入目标：{}".format(value))

    if kind == "table":
        fields = {field: platform_field(pack, a, t, field)
                  for field in pack["apps"][a]["fields"][t]}
        check(app_name, table_name, *fields.values())
        return {"app_name": app_name, "table_name": table_name, "fields": fields}
    field = resolve_field(pack, a, t, name)
    field_name = platform_field(pack, a, t, field)
    check(app_name, table_name, field_name)
    return {"app_name": app_name, "table_name": table_name,
            "field": field, "platform_field": field_name}


def main() -> None:
    parser = argparse.ArgumentParser(description="语义包数据维护（查 / 改 / 删 / 解析）")
    parser.add_argument("--pack", default=str(DEFAULT_PACK), help="语义包 YAML 路径")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("resolve", help="解析名称到平台参数")
    p.add_argument("kind", choices=("table", "field"))
    p.add_argument("--app", required=True)
    p.add_argument("--table", default="", help="表名；kind=field 时必填")
    p.add_argument("--name", default="", help="字段名；kind=table 时用作表名的备用写法")

    p = sub.add_parser("query", help="查询本地记录")
    p.add_argument("--app", required=True)
    p.add_argument("--table", required=True)
    p.add_argument("--where", action="append", default=[], metavar="字段=值", help="过滤条件，可重复，AND")
    p.add_argument("--fields", action="append", default=[], metavar="字段", help="返回字段，可重复")

    p = sub.add_parser("set", help="修改本地记录")
    p.add_argument("--app", required=True)
    p.add_argument("--table", required=True)
    p.add_argument("--record", default="", help="记录 ID；不传时用 --where 定位唯一记录")
    p.add_argument("--where", action="append", default=[], metavar="字段=值")
    p.add_argument("--set", dest="sets", action="append", required=True, metavar="字段=值", help="改字段，可重复")

    p = sub.add_parser("delete", help="删除本地记录")
    p.add_argument("--app", required=True)
    p.add_argument("--table", required=True)
    p.add_argument("--record", default="", help="记录 ID；不传时用 --where 定位唯一记录")
    p.add_argument("--where", action="append", default=[], metavar="字段=值")

    args = parser.parse_args()

    try:
        if args.command == "resolve":
            if args.kind == "field" and not args.table:
                raise PackError("resolve field 需要 --table")
            print(json.dumps(_resolve(args.pack, args.app, args.table, args.name, args.kind),
                             ensure_ascii=False, indent=2))
            return

        if args.command == "query":
            pack = load_pack(args.pack, args.app, (args.table,))
            a = resolve_app(pack, args.app)
            fields = args.fields
            records = query(pack, args.app, args.table, args.where, fields)
            result = {"app": a, "table": resolve_table(pack, a, args.table),
                      "count": len(records), "records": records}
        else:
            sets = args.sets if args.command == "set" else []
            with pack_lock(args.pack):
                pack = load_pack(args.pack, args.app, (args.table,))
                result = mutate_unlocked(args.pack, pack, args.app, args.table, args.record, sets,
                                         args.command == "delete", args.where)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ToolError, OSError) as err:
        emit_error(err)
        sys.exit(2)


if __name__ == "__main__":
    main()
