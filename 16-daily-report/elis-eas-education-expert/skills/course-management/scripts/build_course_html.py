#!/usr/bin/env python3
"""生成课程管理 HTML 页面：展示全部课程，teacher_id 仅作表单默认值。

字段映射、teacher_id 读 timus-team.yaml；班级下拉由页面实时查询平台「班级信息」表，脚本不写平台；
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
DATA_LAYER = SKILL.parent / "timus-app-data"
DATA_SCRIPTS = DATA_LAYER / "scripts"
PACK = DATA_LAYER / "references" / "timus-team.yaml"
DEFAULT_TEMPLATE = SKILL / "assets" / "course-management.html.tpl"
THEME_CSS = SKILL / "assets" / "jany-theme.css"

sys.path.insert(0, str(DATA_SCRIPTS))
from build_cred import write_cred
from build_html import render_html
from pack_lib import (  # noqa: E402
    PackError, load_pack, platform_field, platform_table,
    resolve_app, resolve_field, resolve_table,
)

APP = "EAS"
COURSE_TABLE = "course"
CLASS_TABLE = "class"
TEACHER_TABLE = "teacher"
STUDENT_TABLE = "student"
ENROLLMENT_TABLE = "enrollment"
TEACHER_ID_KEY = "teacher_id"
REQUIRED_ELECTIVE = "必修"

# 语义字段 -> 页面内部 key；前 9 个为可写表单字段，其余只读展示
SEMANTIC_FIELDS: dict[str, str] = {
    "course_name": "course_name",
    "course_intro": "course_intro",
    "class_id": "class_id",
    "teacher_id": "teacher_id",
    "teacher": "teacher",
    "start_at": "start_at",
    "end_at": "end_at",
    "assessment": "assessment",
    "elective_type": "elective_type",
    "hours": "hours",
    "capacity": "capacity",
    "course_id": "course_id",
    "enrolled": "enrolled",          # S.已报人数（Lookup 只读展示）
    "status": "status",
    "class": "class",
}
# 创建课程后自动写选课记录：班级学生 -> 选课记录（S.学生ID + S.课程ID）
STUDENT_FIELDS: dict[str, str] = {"student_id": "student_id", "class_id": "class_id"}
ENROLLMENT_FIELDS: dict[str, str] = {"student_id": "student_id", "course_id": "course_id"}
TEACHER_FIELDS: dict[str, str] = {"teacher_id": "teacher_id", "teacher_name": "teacher_name"}
ASSESS_OPTIONS = ["开卷", "闭卷", "面试"]
ELECTIVE_OPTIONS = ["选修", "必修"]


class BuildError(Exception):
    pass


def _table_fields(pack: dict[str, Any], table_key: str, mapping: dict[str, str],
                  label: str) -> tuple[str, dict[str, str]]:
    """把语义字段映射解析成平台表名 + 平台字段名。"""
    app = resolve_app(pack, APP)
    table = resolve_table(pack, app, table_key)
    out: dict[str, str] = {}
    for key, semantic in mapping.items():
        try:
            canonical = resolve_field(pack, app, table, semantic)
        except PackError as err:
            raise BuildError("{}字段解析失败（{}）：{}".format(label, semantic, err))
        out[key] = platform_field(pack, app, table, canonical)
    return platform_table(pack, app, table), out


def resolve_teacher_id(pack: dict[str, Any]) -> str:
    value = str(pack.get("meta", {}).get(TEACHER_ID_KEY) or "").strip()
    if not value:
        raise BuildError("timus-team.yaml 顶层缺少 teacher_id 全局配置项")
    return value


def render(payload: dict[str, Any], template: str, output: str, force: bool) -> dict[str, Any]:
    text = Path(template).read_text(encoding="utf-8")
    for marker, asset in [("__JANY_THEME__", THEME_CSS), ("__API_JS__", SKILL / "assets/api.js")]:
        if marker in text:
            text = text.replace(marker, asset.read_text(encoding="utf-8"))
    try:
        return render_html(payload, text, output, force)
    except ValueError as err:
        raise BuildError(str(err)) from err


def load_snapshot(path: str | None) -> dict[str, Any] | None:
    """读取构建时快照：首屏数据内嵌进页面，页面不发起网关请求。"""
    if not path:
        return None
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise BuildError("快照读取失败：{}".format(err))
    if not isinstance(data, dict):
        raise BuildError("快照须为 JSON 对象：{}".format(path))
    return data


def build_cred(output: str, force: bool) -> dict[str, Any]:
    try:
        return write_cred(Path(output).resolve().parent, force)
    except SystemExit as err:
        raise BuildError(str(err)) from err


def build_payload(pack, title="课程管理"):
    table_name, fields = _table_fields(pack, COURSE_TABLE, SEMANTIC_FIELDS, "课程表")
    teacher_id = resolve_teacher_id(pack)
    app_name = str(pack["apps"][resolve_app(pack, APP)]["team_code"])
    student_table, student_fields = _table_fields(pack, STUDENT_TABLE, STUDENT_FIELDS, "学生表")
    enroll_table, enroll_fields = _table_fields(pack, ENROLLMENT_TABLE, ENROLLMENT_FIELDS, "选课记录表")
    class_table, class_fields = _table_fields(
        pack, CLASS_TABLE, {"class_id": "class_id", "class_name": "class_name"}, "班级表")
    teacher_table, teacher_fields = _table_fields(pack, TEACHER_TABLE, TEACHER_FIELDS, "教师表")

    return {
        "title": title,
        "submit": {
            "app_name": app_name,
            "table_name": table_name,
            "fields": fields,
            "teacher_id": teacher_id,
            "assess_options": ASSESS_OPTIONS,
            "elective_options": ELECTIVE_OPTIONS,
            "required_elective": REQUIRED_ELECTIVE,
            "student": {"table_name": student_table, "fields": student_fields},
            "enrollment": {"table_name": enroll_table, "fields": enroll_fields},
            "class_info": {"table_name": class_table, "fields": class_fields},
            "teacher_info": {"table_name": teacher_table, "fields": teacher_fields},
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成课程管理页面（卡片式，增删改直连网关）")
    parser.add_argument("--output", required=True, help="输出 HTML 路径")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="页面模板路径")
    parser.add_argument("--title", default="课程管理", help="页面标题")
    parser.add_argument("--no-cred", action="store_true", help="不生成凭证（页面降为只读）")
    parser.add_argument("--snapshot", help="本地快照 JSON 路径：内嵌进页面，首屏不连网关")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的输出与凭证")
    args = parser.parse_args()

    try:
        pack = load_pack(str(PACK), APP,
                         (COURSE_TABLE, CLASS_TABLE, TEACHER_TABLE, STUDENT_TABLE, ENROLLMENT_TABLE))
        payload = build_payload(pack, args.title)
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
    result["teacher_id"] = cfg["teacher_id"]
    if snapshot is not None:
        result["snapshot"] = {"generated_at": snapshot.get("generated_at"),
                              "courses": len(snapshot.get("courses") or [])}
    if cred is not None:
        result["cred"] = cred
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
