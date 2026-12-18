#!/usr/bin/env python3
"""生成课程成绩报告页面：按 S.课程ID 查选课记录，统计并绘制 BI 报告。

字段映射从 timus-team.yaml 解析（选课记录表 + 课程表），脚本不写平台；
页面借 timus-cred.js 访问网关，只读查询。纯标准库。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
DEFAULT_TEMPLATE = SKILL / "assets" / "grade-report.html.tpl"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SKILL.parent / "timus-app-data" / "scripts"))

from build_course_html import (  # noqa: E402
    APP, COURSE_TABLE, BuildError, build_cred, load_pack, load_snapshot, render,
    PACK, _table_fields, resolve_app, resolve_teacher_id,
)
from pack_lib import PackError  # noqa: E402

ENROLL_TABLE = "enrollment"
REPORT_SEMANTICS: dict[str, str] = {
    "course_id": "course_id",  # 过滤条件：S.课程ID = 卡片课程ID，必须解析，缺了会发出空字段名
    "student_id": "student_id",
    "student": "student",
    "class": "class",
    "score": "score",
}
COURSE_SEMANTICS: dict[str, str] = {
    "course_id": "course_id",
    "course_name": "course_name",
    "teacher_id": "teacher_id",
}
PASS_SCORE = 60
EXCELLENT_SCORE = 85


def build_payload(pack, course_page="course.html"):
    enroll_table, enroll_fields = _table_fields(pack, ENROLL_TABLE, REPORT_SEMANTICS, "选课记录表")
    course_table, course_fields = _table_fields(pack, COURSE_TABLE, COURSE_SEMANTICS, "课程表")
    app = resolve_app(pack, APP)
    team_code = str(pack["apps"][app]["team_code"])
    teacher_id = resolve_teacher_id(pack)

    return {
        "title": "成绩报告",
        "report": {
            "app_name": team_code,
            "table_name": enroll_table,
            "fields": enroll_fields,
            "course_page": course_page,
            "pass_score": PASS_SCORE,
            "excellent_score": EXCELLENT_SCORE,
        },
        "course": {
            "table_name": course_table,
            "fields": course_fields,
            "teacher_id": teacher_id,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成课程成绩报告页面（按课程 ID 查选课记录）")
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

    cfg = payload["report"]
    result.update(app_name=cfg["app_name"], table_name=cfg["table_name"])
    course = payload["course"]
    result.update(fields=cfg["fields"], course_table_name=course["table_name"], teacher_id=course["teacher_id"])
    if cred is not None:
        result["cred"] = cred
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
