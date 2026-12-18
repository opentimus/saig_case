#!/usr/bin/env python3
"""生成班级 / 教师 / 学生管理页面。

表名、字段名全部从 timus-team.yaml 解析；页面加载后查全量数据，增删改由用户在页面点击完成。
复用 build_course_html.py 的主题注入、渲染与凭证脚本。纯标准库，不写平台。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))

from build_course_html import BuildError, PACK, build_cred, render  # noqa: E402
from pack_lib import (  # noqa: E402
    PackError, load_pack, platform_field, platform_table,
    resolve_app, resolve_table,
)

APP = "EAS"
DEFAULT_TEMPLATE = SKILL / "assets" / "master-data.html.tpl"
RELATED_TABLES = ("class", "teacher", "student", "course", "enrollment")

KINDS: dict[str, dict[str, Any]] = {
    "class": {
        "title": "班级管理",
        "label": "班级",
        "table": "class",
        "code_field": "class_id",
        "name_field": "class_name",
        "created_field": "",
        "form": [
            {"key": "class_name", "label": "班级名称", "type": "text", "required": True},
        ],
        "delete_checks": [
            {"label": "学生", "key": "students", "mode": "block",
             "table": "student", "field": "class_id"},
            {"label": "课程", "key": "courses", "mode": "block",
             "table": "course", "field": "class_id"},
        ],
    },
    "teacher": {
        "title": "教师管理",
        "label": "教师",
        "table": "teacher",
        "code_field": "teacher_id",
        "name_field": "teacher_name",
        "created_field": "",
        "form": [
            {"key": "teacher_name", "label": "教师姓名", "type": "text", "required": True},
        ],
        "delete_checks": [
            {"label": "课程", "key": "courses", "mode": "warn",
             "table": "course", "field": "teacher_id"},
        ],
    },
    "student": {
        "title": "学生管理",
        "label": "学生",
        "table": "student",
        "code_field": "student_id",
        "name_field": "student_name",
        "created_field": "",
        "form": [
            {"key": "student_name", "label": "学生姓名", "type": "text", "required": True},
            {"key": "class_id", "label": "班级", "type": "select", "source": "class_id",
             "as": "text", "required": True},
            {"key": "gender", "label": "性别", "type": "select", "source": "gender", "required": True},
        ],
        "delete_checks": [],
    },
}

OPTION_DEFS: dict[str, dict[str, Any]] = {
    "class_id": {"table": "class", "value": "class_id", "label": "class_name"},
    "gender": {"static": ["男", "女"]},
}


def table_info(pack: dict[str, Any], table_key: str) -> tuple[str, dict[str, str]]:
    app = resolve_app(pack, APP)
    table = resolve_table(pack, app, table_key)
    fields = {
        key: platform_field(pack, app, table, key)
        for key in pack["apps"][app]["fields"][table]
    }
    return platform_table(pack, app, table), fields


def build_payload(pack, kind, title=None):
    spec = KINDS[kind]
    app = resolve_app(pack, APP)
    table_name, fields = table_info(pack, spec["table"])
    for key in (spec["code_field"], spec["name_field"], spec["created_field"]):
        if key and key not in fields:
            raise BuildError("表 {} 缺少字段 {}".format(table_key_name(spec), key))
    for item in spec["form"]:
        if item["key"] not in fields:
            raise BuildError("表 {} 缺少可写字段 {}".format(table_key_name(spec), item["key"]))

    related: dict[str, Any] = {}
    for key in RELATED_TABLES:
        rel_name, rel_fields = table_info(pack, key)
        related[key] = {"table_name": rel_name, "fields": rel_fields}

    return {
        "title": title or spec["title"],
        "kind": kind,
        "submit": {
            "app_name": str(pack["apps"][app]["team_code"]),
            "table_name": table_name,
            "fields": fields,
            "label": spec["label"],
            "code_field": spec["code_field"],
            "name_field": spec["name_field"],
            "created_field": spec["created_field"],
            "form": spec["form"],
            "delete_checks": spec["delete_checks"],
            "option_defs": {item["source"]: OPTION_DEFS[item["source"]]
                            for item in spec["form"] if "source" in item},
            "related": related,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成班级 / 教师 / 学生管理页面")
    parser.add_argument("--kind", required=True, choices=sorted(KINDS), help="页面类型")
    parser.add_argument("--output", required=True, help="输出 HTML 路径")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="页面模板路径")
    parser.add_argument("--title", help="页面标题，默认按类型取")
    parser.add_argument("--no-cred", action="store_true", help="不生成凭证（页面降为只读）")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的输出与凭证")
    args = parser.parse_args()

    try:
        pack = load_pack(str(PACK), APP, RELATED_TABLES)
        payload = build_payload(pack, args.kind, args.title)
        result = render(payload, args.template, args.output, args.force)
        cred = None if args.no_cred else build_cred(args.output, args.force)
    except (BuildError, OSError, PackError, json.JSONDecodeError, KeyError) as err:
        print("生成失败：{}".format(err), file=sys.stderr)
        return 2

    cfg = payload["submit"]
    result.update(app_name=cfg["app_name"], table_name=cfg["table_name"])
    result.update(kind=args.kind, fields=len(cfg["fields"]))
    if cred is not None:
        result["cred"] = cred
    print(json.dumps(result, ensure_ascii=False))
    return 0


def table_key_name(spec: dict[str, Any]) -> str:
    return str(spec.get("table") or spec.get("label") or "目标表")


if __name__ == "__main__":
    sys.exit(main())
