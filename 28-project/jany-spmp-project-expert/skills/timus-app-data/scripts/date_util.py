#!/usr/bin/env python3
"""唯一用途：把「第 N 天」起止换算成真实日期（第 1 天 = --start-date）。

  date_util.py batch --start-date 2026-12-01 --task '环境部署|1|2' --task '联调|3|5'

输出每条任务的 start_/end_ 日期、DateTime（YYYY-MM-DD HH:mm:ss）与中文星期标签。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta

from errors import DateError, ToolError, emit_error

WEEKDAY_CN = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def _parse_day(text: str) -> date:
    return datetime.strptime(text, "%Y-%m-%d").date()


def _fmt(day: date) -> str:
    return day.strftime("%Y-%m-%d")


def _day_fields(day: date) -> dict[str, str]:
    return {"date": _fmt(day),
            "datetime": "{} 00:00:00".format(_fmt(day)),
            "label": "{} {}".format(_fmt(day), WEEKDAY_CN[day.weekday()])}


def _nth_day(base: date, n: int) -> date:
    if n < 1:
        raise DateError("天数必须 >= 1，收到 {}".format(n))
    return base + timedelta(days=n - 1)


def _range_payload(base: date, start_day: int, end_day: int) -> dict[str, object]:
    start = _nth_day(base, start_day)
    end = _nth_day(base, end_day)
    if end < start:
        raise DateError(
            "结束日期 {} 早于开始日期 {}，请核对第几天开始/结束".format(_fmt(end), _fmt(start))
        )
    payload: dict[str, object] = {"start_day": start_day, "end_day": end_day}
    for key, value in _day_fields(start).items():
        payload["start_" + key] = value
    for key, value in _day_fields(end).items():
        payload["end_" + key] = value
    return payload


def _parse_task(raw: str) -> tuple[str, int, int]:
    """解析 --task '任务名|开始天|结束天'，以竖线分隔，任务名不可含竖线。"""
    parts = raw.split("|")
    if len(parts) != 3 or not parts[0].strip():
        raise DateError("--task 格式应为 '任务名|开始天|结束天'，收到：{}".format(raw))
    name = parts[0].strip()
    try:
        return name, int(parts[1]), int(parts[2])
    except ValueError:
        raise DateError("--task 的开始天/结束天必须是整数，收到：{}".format(raw))


def main() -> None:
    parser = argparse.ArgumentParser(description="把「第 N 天」起止换算成真实日期")
    sub = parser.add_subparsers(dest="command", required=True)

    bat = sub.add_parser("batch", help="一次换算多条任务的起止日期")
    bat.add_argument("--start-date", required=True, help="第 1 天对应的日期 YYYY-MM-DD")
    bat.add_argument("--task", action="append", default=[], metavar="任务名|开始天|结束天",
                     help="一条任务，可重复传入；如 --task '环境部署|1|2'")

    args = parser.parse_args()
    if not args.task:
        emit_error(DateError("batch 至少传入一条 --task"), "日期计算错误")
        sys.exit(2)

    base = _parse_day(args.start_date)
    items: list[dict[str, object]] = []
    try:
        for raw in args.task:
            name, start_day, end_day = _parse_task(raw)
            item: dict[str, object] = {"task": name}
            item.update(_range_payload(base, start_day, end_day))
            items.append(item)
    except (ToolError, ValueError) as exc:
        emit_error(exc, "日期计算错误")
        sys.exit(2)

    print(json.dumps({"start_date": _fmt(base), "count": len(items), "items": items},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
