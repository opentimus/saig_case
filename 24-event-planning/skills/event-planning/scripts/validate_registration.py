#!/usr/bin/env python3
"""报名信息本地校验：只做格式检查与规范化，不联网、不写云端。纯标准库。

用法：
  validate_registration.py --activity 活动名 --input -   # stdin 传 JSON 数组或单对象
  validate_registration.py --activity 活动名 --name 张三 --contact 13800000000
成功输出 JSON 到 stdout；有错误时退出码 2。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

NAME_MAX = 32
CONTACT_MAX = 64
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _has_control(text: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in text)


def validate_row(row: dict[str, Any], activity_default: str, index: int) -> tuple[dict[str, str] | None, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    name = _clean(row.get("name"))
    contact = _clean(row.get("contact"))
    activity = _clean(row.get("activity")) or _clean(activity_default)

    for label, value, limit in (("姓名", name, NAME_MAX), ("联系方式", contact, CONTACT_MAX), ("活动", activity, NAME_MAX * 2)):
        if not value:
            errors.append(f"第 {index} 条缺少{label}")
        elif len(value) > limit:
            errors.append(f"第 {index} 条{label}超过 {limit} 字")
        elif _has_control(value):
            errors.append(f"第 {index} 条{label}含控制字符或换行")

    if contact and not _has_control(contact):
        if not (PHONE_RE.match(contact) or EMAIL_RE.match(contact)):
            warnings.append(f"第 {index} 条联系方式「{contact}」既非 11 位手机号也非邮箱，请确认")

    if errors:
        return None, errors, warnings
    return {"name": name, "contact": contact, "activity": activity}, errors, warnings


def validate(rows: list[Any], activity_default: str) -> dict[str, Any]:
    out: list[dict[str, str]] = []
    errors: list[str] = []
    warnings: list[str] = []
    if not rows:
        return {"ok": False, "rows": out, "errors": ["没有待校验的报名记录"], "warnings": warnings}
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            errors.append(f"第 {index} 条应为对象")
            continue
        cleaned, row_errors, row_warnings = validate_row(row, activity_default, index)
        errors.extend(row_errors)
        warnings.extend(row_warnings)
        if cleaned:
            out.append(cleaned)
    return {"ok": not errors, "rows": out, "errors": errors, "warnings": warnings}


def _rows_from_input(raw_path: str) -> list[Any]:
    if raw_path in ("-", ""):
        text = sys.stdin.read()
    else:
        with open(raw_path, encoding="utf-8") as handle:
            text = handle.read()
    data = json.loads(text)
    if isinstance(data, dict):
        if "items" in data and isinstance(data["items"], list):
            return data["items"]
        return [data]
    if isinstance(data, list):
        return data
    raise ValueError("输入应为 JSON 数组或对象")


def main() -> int:
    parser = argparse.ArgumentParser(description="报名信息本地校验（不联网）")
    parser.add_argument("--activity", default="", help="默认活动名；记录自带的 activity 优先")
    parser.add_argument("--name", default="", help="单条：姓名")
    parser.add_argument("--contact", default="", help="单条：联系方式")
    parser.add_argument("--input", default="", help="JSON 文件路径；- 表示 stdin")
    args = parser.parse_args()

    if args.name or args.contact:
        rows: list[Any] = [{"name": args.name, "contact": args.contact}]
    elif args.input:
        try:
            rows = _rows_from_input(args.input)
        except (OSError, ValueError) as err:
            json.dump({"ok": False, "rows": [], "errors": [f"输入解析失败：{err}"], "warnings": []},
                      sys.stdout, ensure_ascii=False)
            sys.stdout.write("\n")
            return 2
    else:
        json.dump({"ok": False, "rows": [], "errors": ["请用 --name/--contact 传单条，或 --input 传 JSON"], "warnings": []},
                  sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
        return 2

    result = validate(rows, args.activity)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
