#!/usr/bin/env python3
"""生成看板页面，可选写本机凭证；平台参数全部来自语义包 roles，不写平台。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
PACK = HERE.parent / "references" / "timus-team.yaml"
TEMPLATE = SKILLS / "defect-management" / "assets" / "defect-board.html.tpl"

sys.path.insert(0, str(HERE))
from build_cred import write_cred  # noqa: E402
from build_html import BuildError, render  # noqa: E402
from pack_lib import (  # noqa: E402
    PackError, load_pack, platform_field, platform_table,
)

APP = "03.SPMP.TIMUS"
DEFECT_TABLE = "缺陷问题"
TASK_TABLE = "任务进度"
DEFECT_STATUSES = ("待启动", "处理中", "已完成", "已验收")
DEFECT_LEVELS = ("S", "A", "B+", "B", "C")


def _role_fields(pack: dict[str, Any], app: str, table: str, roles: tuple[str, ...],
                 required: bool = True) -> dict[str, str]:
    out: dict[str, str] = {}
    for role in roles:
        field = pack["apps"][app]["roles"].get(table, {}).get(role, "")
        if not field:
            if required:
                raise BuildError("应用 {} / 表 {} 未声明角色 {}".format(app, table, role))
            continue
        out[role] = platform_field(pack, app, table, field)
    return out


def build_page(output: str, title: str, *, template=TEMPLATE, seed=None,
               cred=False, relay_port=47831, force=False) -> dict[str, Any]:
    pack = load_pack(str(PACK), APP)
    app_name = pack["apps"][APP]["team_code"]
    table_name = platform_table(pack, APP, DEFECT_TABLE)
    defect_fields = _role_fields(pack, APP, DEFECT_TABLE,
                                 ("bug", "bug_id", "task_id", "level", "status", "description",
                                  "project", "assignee"))
    task_fields = _role_fields(pack, APP, TASK_TABLE,
                               ("task_id", "task_name", "project", "status"), required=False)
    task = None
    if task_fields:
        task = {
            "app_name": app_name,
            "table_name": platform_table(pack, APP, TASK_TABLE),
            "fields": task_fields,
            "page_size": 100,
            "max_records": 1000,
        }
    seed = json.loads(Path(seed).expanduser().read_text(encoding="utf-8")) if seed else []
    if not isinstance(seed, list):
        raise BuildError("--seed 须为数组")
    payload = {
        "title": title, "seed": seed,
        "defect": {
            "app_name": app_name, "table_name": table_name, "fields": defect_fields,
            "statuses": DEFECT_STATUSES, "levels": DEFECT_LEVELS,
            "page_size": 50, "max_records": 500,
        },
    }
    if task:
        payload["task"] = task
    result = render(payload, template, output, force)
    if cred:
        result["cred"] = write_cred(Path(result["output"]).parent, relay_port, force)
    result.update({"app_name": app_name, "table_name": table_name, "seed": len(seed),
                   "statuses": list(DEFECT_STATUSES), "levels": list(DEFECT_LEVELS)})
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="生成缺陷看板页面（不写平台）")
    cmd = parser.add_subparsers(dest="command", required=True).add_parser("defect")
    cmd.add_argument("--output", required=True, help="输出 HTML 路径")
    cmd.add_argument("--template", default=str(TEMPLATE), help="页面模板路径")
    cmd.add_argument("--title", default="缺陷管理看板")
    cmd.add_argument("--cred", action="store_true", help="在页面同目录生成 timus-cred.js（600）")
    cmd.add_argument("--relay-port", type=int, default=47831)
    cmd.add_argument("--force", action="store_true", help="允许覆盖已存在的文件")
    cmd.add_argument("--seed", help="首屏数据 JSON 文件（可选，页面会自动拉取全量）")
    args = parser.parse_args()

    try:
        result = build_page(args.output, args.title, template=args.template, seed=args.seed,
                            cred=args.cred, relay_port=args.relay_port, force=args.force)
    except SystemExit as err:
        print(str(err), file=sys.stderr)
        return 2
    except (BuildError, PackError, OSError, json.JSONDecodeError, KeyError) as err:
        print("生成失败：{}".format(err), file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
