#!/usr/bin/env python3
"""一次调用完成待办写库前的全部解析：应用/表/字段平台名、成员 open_id、估点归一，直接产出 apaas_add_record 参数。

用法：
  prep_task.py --app TODO --table task --input - <<'JSON'
  {"items": [{"task": "检查字幕", "assignee": "左左", "points": "2"}]}
  JSON

只读本地语义包（默认脚本同目录上级 references/timus-team.yaml），不写平台、不改缓存。
成员映射为低频数据，直接读 pack 的 records.member；未命中或多条重名记入 failed，成功条目照常返回；全部失败才 exit 2。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from errors import ToolError, emit_error
from pack_lib import (  # pyright: ignore[reportMissingImports]
    PackError, is_placeholder, load_pack, platform_field, platform_table,
    resolve_app, resolve_field, resolve_table,
)
from point_util import PointError, normalize

SKILL = Path(__file__).resolve().parents[1]
DEFAULT_PACK = SKILL / "references" / "timus-team.yaml"

# 语义字段候选：按顺序尝试，命中即用（避免「待办」同时命中 sys.task / sys.task_id）。
FIELD_ALIASES = {
    "task": ("sys.task", "待办", "任务", "task"),
    "assignee": ("sys.assignee", "负责人", "assignee"),
    "points": ("sys.points", "估点", "点数", "points"),
}


def _pick_field(pack: dict[str, Any], app: str, table: str, role: str) -> str:
    for candidate in FIELD_ALIASES[role]:
        try:
            return resolve_field(pack, app, table, candidate)
        except PackError:
            continue
    raise PackError("字段「{}」在 {}/{} 中无法唯一解析".format(role, app, table))


def _member_map(pack: dict[str, Any], app: str) -> dict[str, list[dict[str, str]]]:
    """姓名 → [{record_id, open_id}]；同名多记录保留全部，供上层判断。"""
    rows = pack["apps"][app].get("records", {}).get("member", {})
    index: dict[str, list[dict[str, str]]] = {}
    for record_id, row in rows.items():
        name = str(row.get("sys.member_name") or "").strip()
        open_id = str(row.get("sys.member") or "").strip()
        if name and open_id:
            index.setdefault(name, []).append({"record_id": record_id, "open_id": open_id})
    return index


def build(pack: dict[str, Any], app: str, table: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    a = resolve_app(pack, app)
    t = resolve_table(pack, a, table)
    app_name = str(pack["apps"][a]["team_code"])
    table_name = platform_table(pack, a, t)
    for label, value in (("app_name", app_name), ("table_name", table_name)):
        if is_placeholder(value):
            raise PackError("{} 仍为占位符（{}），禁止作为平台参数".format(label, value))

    fields = {role: platform_field(pack, a, t, _pick_field(pack, a, t, role))
              for role in ("task", "assignee", "points")}
    members = _member_map(pack, a)

    out: list[dict[str, Any]] = []
    problems: list[str] = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            problems.append(f"第 {index} 条待办须为对象")
            continue
        task = str(item.get("task") or "").strip()
        assignee = str(item.get("assignee") or "").strip()
        raw_points = item.get("points")
        if not task:
            problems.append("第 {} 条缺少待办文本".format(index))
            continue
        hits = members.get(assignee, [])
        if not hits:
            problems.append("第 {} 条负责人「{}」不在成员表；现有成员：{}".format(
                index, assignee, "、".join(sorted(members))))
            continue
        if len(hits) > 1:
            problems.append("第 {} 条负责人「{}」重名 {} 条（{}），请确认".format(
                index, assignee, len(hits), "、".join(h["record_id"] for h in hits)))
            continue

        payload: list[dict[str, Any]] = [{"name": fields["task"], "value": [{"text": task, "type": "text"}]},
                                         {"name": fields["assignee"], "value": [{"id": hits[0]["open_id"]}]}]
        points: float | None = None
        if raw_points not in (None, ""):
            try:
                points = float(normalize(str(raw_points))["text"])
            except PointError as err:
                problems.append("第 {} 条估点不合法：{}".format(index, err))
                continue
            payload.append({"name": fields["points"], "value": points})
        out.append(payload)

    if not out:
        raise PackError("；".join(problems) or "没有可写入的待办")
    result: dict[str, Any] = {"app_name": app_name, "table_name": table_name, "payloads": out}
    if problems:
        result["failed"] = problems
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="待办写库前一次性解析（只读本地语义包）")
    parser.add_argument("--app", default="TODO")
    parser.add_argument("--table", default="task")
    parser.add_argument("--pack", default=str(DEFAULT_PACK))
    parser.add_argument("--input", default="-", help="JSON 文件路径，- 表示 stdin")
    args = parser.parse_args()

    try:
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).expanduser().read_text(encoding="utf-8")
        data = json.loads(raw)
        items = data.get("items") if isinstance(data, dict) else data
        if not isinstance(items, list) or not items:
            raise PackError("输入须为待办数组，或 {\"items\": [...]}")
        pack = load_pack(args.pack, args.app, (args.table,))
        print(json.dumps(build(pack, args.app, args.table, items), ensure_ascii=False, separators=(",", ":")))
    except (ToolError, OSError, json.JSONDecodeError) as err:
        emit_error(err)
        sys.exit(2)


if __name__ == "__main__":
    main()
