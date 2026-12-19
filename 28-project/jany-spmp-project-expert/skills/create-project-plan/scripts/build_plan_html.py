#!/usr/bin/env python3
"""把归一化后的项目计划 JSON 生成自包含甘特图 HTML（纯标准库）。

点「保存并写入」时页面直连网关 record/add 逐条写入，令牌不进页面：
网关地址与个人令牌写入同目录 timus-cred.js（600），本 HTML 可安全分享。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "timus-app-data" / "scripts"))
from cred_util import assert_no_leak, cred_path, write_cred  # noqa: E402
from pack_lib import load_pack, resolve_app  # noqa: E402
from timus_config import read_connector  # noqa: E402

PACK = Path(__file__).resolve().parents[2] / "timus-app-data" / "references" / "timus-team.yaml"

SKILL = Path(__file__).resolve().parents[1]
TPL = SKILL / "assets" / "gantt.html.tpl"
KEYS = ("里程碑", "任务", "角色", "估点", "优先级", "第几天开始", "第几天结束")
ADD_PATH = "/api/lowcode/normal/dify/app/table/record/add"
EDIT_PATH = "/api/lowcode/normal/dify/app/table/record/edit"
PAGE_PATH = "/api/lowcode/normal/dify/app/table/record/page"
DEFAULT_RELAY_PORT = 47832


def plain_key(name: str) -> str:
    return str(name).strip().removeprefix("S.")


def normalize(rows: list) -> list:
    out = []
    for index, raw in enumerate(rows, 1):
        if not isinstance(raw, dict):
            raise ValueError("第 {} 行不是对象".format(index))
        source = {plain_key(k): v for k, v in raw.items()}
        item = {}
        for key in KEYS:
            value = source.get(key)
            if value is None or str(value).strip() == "":
                raise ValueError("第 {} 行缺少 {}".format(index, key))
            item[key] = value
        try:
            points = Decimal(str(item["估点"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if not points.is_finite():
                raise ValueError
            item["估点"] = float(points)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("第 {} 行 S.估点 不是有效数值".format(index)) from exc
        for key in ("优先级", "第几天开始", "第几天结束"):
            try:
                value = Decimal(str(item[key]))
                if not value.is_finite() or value != value.to_integral_value():
                    raise ValueError
                item[key] = int(value)
            except (InvalidOperation, ValueError) as exc:
                raise ValueError("第 {} 行 {} 不是整数".format(index, key)) from exc
        if item["第几天结束"] < item["第几天开始"]:
            raise ValueError("第 {} 行结束天数小于开始天数".format(index))
        out.append(item)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="生成项目计划甘特图 HTML（直连写入）")
    parser.add_argument("--input", default="-", help="输入 JSON 路径，- 表示 stdin")
    parser.add_argument("--output", required=True, help="输出 HTML 路径")
    parser.add_argument("--app", default="03.SPMP.TIMUS", help="平台 app_name")
    parser.add_argument("--table", default="项目计划", help="平台 table_name")
    parser.add_argument("--relay-port", type=int, default=DEFAULT_RELAY_PORT, help="预览 CSP 转发器端口")
    parser.add_argument("--feature-app", default="DEV", help="「导入计划」特性来源 app_name")
    parser.add_argument("--feature-table", default="产品特性", help="「导入计划」特性来源 table_name")
    args = parser.parse_args()

    raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    data = json.loads(raw)
    if isinstance(data, dict):
        rows = data.get("rows", [])
        project_id = data.get("project_id") or data.get("S.项目ID") or ""
        project_name = data.get("project_name") or data.get("S.项目") or ""
    elif isinstance(data, list):
        rows = data
        project_id = ""
        project_name = ""
    else:
        raise ValueError("输入 JSON 应为对象或数组")
    if not isinstance(rows, list):
        raise ValueError("rows 必须是数组（允许为空，页面可手动新增或导入）")

    rows = normalize(rows)
    # 平台 appName 取语义包 team_code（SPMP），传应用名会 403 team_not_found
    pack = load_pack(str(PACK), target_app=args.app)
    app_name = str(pack["apps"][resolve_app(pack, args.app)]["team_code"])
    payload = {"project_id": str(project_id), "project_name": str(project_name), "rows": rows}
    embedded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    embedded = (embedded.replace("&", "\\u0026").replace("<", "\\u003c")
                .replace(">", "\\u003e").replace("</", "<\\/"))

    conf = {"base": "", "relay": "http://127.0.0.1:{}/relay".format(args.relay_port),
            "token": "", "app": app_name, "table": args.table, "addPath": ADD_PATH,
            "pagePath": PAGE_PATH, "editPath": EDIT_PATH, "featureApp": args.feature_app,
            "featureTable": args.feature_table}
    conf_text = json.dumps(conf, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    template = TPL.read_text(encoding="utf-8")
    rendered = (template.replace("__PLAN_DATA__", embedded)
                .replace("__CONF__", conf_text)
                .replace("__PROJECT_NAME__", html.escape(str(project_name))))
    assert_no_leak(rendered, read_connector())
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(rendered, encoding="utf-8")
    os.chmod(target, 0o644)

    cred = write_cred(cred_path(target.parent), args.relay_port)
    print(json.dumps({"html": str(target), "cred": cred["cred"], "rows": len(rows)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
