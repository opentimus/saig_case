#!/usr/bin/env python3
"""页面数据组装的纯函数：平台字段取值 / 行映射 / 计划空值剔除。

供 prepare_progress.py 与测试共用，不依赖网络与令牌。
字段参数均为「逻辑键 → 平台字段名」映射，由语义包解析后传入。
"""
from __future__ import annotations

import timus_api


def field_value(row: dict, name: str):
    return timus_api.get_field(row, name)


def field_text(row: dict, name: str) -> str:
    return timus_api.text(field_value(row, name))


def field_num(row: dict, name: str) -> float:
    return timus_api.num(field_value(row, name))


def field_raw(row: dict, name: str):
    value = field_value(row, name)
    if isinstance(value, list) and value:
        first = value[0]
        return str(first.get("text") or "") if isinstance(first, dict) else str(first)
    return value


def task_row(row: dict, fields: dict[str, str], project_id: str) -> dict:
    return {
        "id": row.get("id", ""),
        "project_id": project_id,
        "里程碑": field_text(row, fields["milestone"]),
        "任务状态": field_text(row, fields["status"]),
        "任务": field_text(row, fields["task"]),
        "估点": round(field_num(row, fields["point"]), 2),
        "start": field_text(row, fields["start"])[:10],
        "end": field_text(row, fields["end"])[:10],
    }


def plan_row(row: dict, fields: dict[str, str]) -> dict | None:
    start = field_raw(row, fields["day_start"])
    end = field_raw(row, fields["day_end"])
    if start in (None, "") or end in (None, ""):
        return None
    return {
        "里程碑": field_text(row, fields.get("milestone", "")),
        "任务": field_text(row, fields.get("task", "")),
        "估点": round(field_num(row, fields.get("point", "")), 2),
        "第几天开始": int(timus_api.num(start)),
        "第几天结束": int(timus_api.num(end)),
    }


def normalize_plan(rows: list[dict], fields: dict[str, str], project_id: str = "") -> list[dict]:
    out = []
    for row in rows:
        item = plan_row(row, fields)
        if item:
            if project_id:
                item["project_id"] = project_id
            out.append(item)
    return out
