#!/usr/bin/env python3
"""点数口径：正数、两位小数、四舍五入（ROUND_HALF_UP）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from errors import ToolError, emit_error

CENT = Decimal("0.01")
# 合法输入：正数，可带小数；不接受正负号、科学计数法。
RAW_PATTERN = re.compile(r"\d+(?:\.\d+)?|\.\d+")


class PointError(ToolError):
    """点数不合法。"""


def normalize(raw: str) -> dict[str, object]:
    text = (raw or "").strip()
    if not text:
        raise PointError("点数不能为空")
    if not RAW_PATTERN.fullmatch(text):
        raise PointError("点数须为正数（可带小数，不接受符号或科学计数法）：{}".format(raw))
    try:
        cents = Decimal(text).quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise PointError("点数不是有效数值或超出可处理范围：{}".format(raw))
    if cents <= 0:
        raise PointError("点数必须大于 0，收到：{}".format(raw))
    return {"text": "{:.2f}".format(cents), "cents": int((cents * 100).to_integral_value())}


def main() -> None:
    parser = argparse.ArgumentParser(description="点数归一化为两位小数")
    parser.add_argument("raw", help="原始点数，如 6.567")
    args = parser.parse_args()
    try:
        payload = normalize(args.raw)
    except PointError as err:
        emit_error(err, "点数口径错误")
        sys.exit(2)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
