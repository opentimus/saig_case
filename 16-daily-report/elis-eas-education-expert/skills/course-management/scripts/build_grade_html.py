#!/usr/bin/env python3
"""生成成绩导入页面：三段式（导入表格 → 学生列表 → 提交），按课程 ID 定位选课记录。

字段映射从 timus-team.yaml 解析（enrollment 表），脚本不写平台；
页面借 timus-cred.js 访问网关，用户点一次即落库。纯标准库。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
DEFAULT_TEMPLATE = SKILL / "assets" / "grade-import.html.tpl"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SKILL.parent / "timus-app-data" / "scripts"))

from build_course_html import (  # noqa: E402
    APP, COURSE_TABLE, BuildError, build_cred, load_pack, load_snapshot, render,
    PACK, _table_fields, resolve_app, resolve_teacher_id,
)
from pack_lib import PackError  # noqa: E402

ENROLL_TABLE = "enrollment"
# 页面内部 key -> 语义字段名
SEMANTIC_FIELDS: dict[str, str] = {
    "student_id": "student_id",
    "student": "student",
    "course_id": "course_id",
    "course": "course",
    "score": "score",
}
# 课程页数据：页面加载时自动列出该教师的课程，供选择后拉取学生名单
COURSE_SEMANTICS: dict[str, str] = {
    "course_id": "course_id",
    "course_name": "course_name",
    "teacher_id": "teacher_id",
}


def build_payload(pack, course_page="course.html"):
    table_name, fields = _table_fields(pack, ENROLL_TABLE, SEMANTIC_FIELDS, "选课记录表")
    course_table, course_fields = _table_fields(pack, COURSE_TABLE, COURSE_SEMANTICS, "课程表")
    team_code = str(pack["apps"][resolve_app(pack, APP)]["team_code"])
    course = {"app_name": team_code, "table_name": course_table,
              "fields": course_fields, "teacher_id": resolve_teacher_id(pack)}

    return {
        "title": "导入成绩",
        "submit": {
            "app_name": team_code,
            "table_name": table_name,
            "fields": fields,
            "course_page": course_page,
        },
        "course": course,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成成绩导入页面（三段式，按课程 ID 查选课记录）")
    parser.add_argument("--output", required=True, help="输出 HTML 路径")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="页面模板路径")
    parser.add_argument("--course-page", default="course.html", help="返回课程页的相对路径")
    parser.add_argument("--no-cred", action="store_true", help="不生成凭证（页面降为只读）")
    parser.add_argument("--snapshot", help="本地快照 JSON 路径：内嵌进页面，首屏不连网关")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的输出与凭证")
    args = parser.parse_args()

    try:
        pack = load_pack(str(PACK), APP, (ENROLL_TABLE, COURSE_TABLE))
        payload = build_payload(pack, args.course_page)
        snapshot = load_snapshot(args.snapshot)
        if snapshot:
            payload["snapshot"] = snapshot
        result = render(payload, args.template, args.output, args.force)
        cred = None if args.no_cred else build_cred(args.output, args.force)
    except (BuildError, OSError, PackError, json.JSONDecodeError, KeyError) as err:
        print("生成失败：{}".format(err), file=sys.stderr)
        return 2

    cfg = payload["submit"]
    result.update(app_name=cfg["app_name"], table_name=cfg["table_name"])
    course = payload["course"]
    result.update(fields=cfg["fields"], course_table_name=course["table_name"], teacher_id=course["teacher_id"])
    if cred is not None:
        result["cred"] = cred
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
