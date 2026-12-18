#!/usr/bin/env python3
"""生成选修管理页面：从语义包解析 app / 表 / 字段，渲染 assets/elective.html.tpl。

页面加载即查询（学生、全校课程、我的选课并行，确认班级再查本班），勾选后点提交直接写入选课记录；
写入走同目录 timus-cred.js + 本机 csp_relay.py，助手不代写。
通常由 open_elective.py 串联调用（还负责生成凭证与启动 relay）。

平台限制（改动这里前先看）：
- `学生信息` 的 `S.学生ID` 是 AutoNumber，等值过滤直接 403 → 只能全量取回后本地比对；
- 课程不依赖 composite_query，按班级各查一次再合并，语法稳定；
- 写入后平台快照有秒级延迟，刷新一次可能拿到旧值。

用法：
  build_elective.py --out <目录> [--name elective.html] [--student-id TXS-007] [--force]
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parents[1]
SKILLS_ROOT = SKILL_DIR.parent
sys.path.insert(0, str(SKILLS_ROOT / "timus-app-data" / "scripts"))

from errors import ToolError, emit_error  # noqa: E402
from pack_lib import (  # noqa: E402
    PackError,
    is_placeholder,
    load_pack,
    platform_field,
    platform_table,
    resolve_app,
)

APP = "EAS"
STUDENT, COURSE, ENROLL = "student", "course", "enrollment"
DEFAULT_PACK = str(SKILLS_ROOT / "timus-app-data" / "references" / "timus-team.yaml")
TEMPLATE = SKILL_DIR / "assets" / "elective.html.tpl"


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def build_payload(pack: dict[str, Any], app: str, student_id: str, global_class_id: str) -> dict[str, Any]:
    app_name = str(pack["apps"][app]["team_code"]).strip()
    if is_placeholder(app_name):
        raise PackError("team_code 仍为占位符（{}），禁止作为平台参数".format(app_name))
    tables, fields = {}, {}
    for key, table, names in (
        ("student", STUDENT, "student_id student_name class_id class"),
        ("course", COURSE, "course_id course_name teacher start_at end_at assessment hours "
                           "capacity enrolled class_id status elective_type"),
        ("enroll", ENROLL, "enrollment_id student_id course_id course teacher elective_type score"),
    ):
        tables[key] = platform_table(pack, app, table)
        if is_placeholder(tables[key]):
            raise PackError(f"表 {table} 仍是占位符")
        mapping = {name: platform_field(pack, app, table, name) for name in names.split()}
        fields[key] = mapping
        missing = [key for key in mapping if is_placeholder(mapping[key])]
        if missing:
            raise PackError("表 {} 的字段仍为占位符：{}".format(table, "、".join(missing)))
    return {
        "title": "选修管理",
        "student_id": student_id,
        "global_class_id": global_class_id,
        "app_name": app_name,
        "tables": tables,
        "fields": fields,
    }


def build_page(args: argparse.Namespace) -> dict:
    pack = load_pack(args.pack, APP, (STUDENT, COURSE, ENROLL))
    app = resolve_app(pack, APP)
    student_id = str(args.student_id or pack["meta"].get("student_id") or "").strip()
    if not student_id:
        raise PackError("语义包未配置 student_id；请补 meta 或传 --student-id")
    if is_placeholder(student_id):
        raise PackError("student_id 为占位值（{}），请先改成真实学号".format(student_id))
    payload = build_payload(pack, app, student_id, args.global_class_id)

    template = Path(args.template).read_text(encoding="utf-8")
    if "__TITLE__" not in template or "__DATA_JSON__" not in template:
        raise PackError("模板缺少 __TITLE__ 或 __DATA_JSON__ 占位符")

    out_dir = Path(args.out).expanduser().resolve()
    page = (out_dir / args.name).resolve()
    roots = (SKILLS_ROOT.parent, Path.cwd().resolve(),
             Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve())
    if not any(_inside(page, root) for root in roots):
        raise PackError("输出路径须在项目目录 / 当前目录 / 临时目录内：{}".format(page))
    if page.exists() and not args.force:
        raise PackError("页面已存在，如需覆盖请加 --force：{}".format(page))
    out_dir.mkdir(parents=True, exist_ok=True)

    data = (json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    text = template.replace("__TITLE__", htmllib.escape(payload["title"])).replace("__DATA_JSON__", data)
    if not page.exists() or page.read_bytes() != text.encode("utf-8"):
        page.write_text(text, encoding="utf-8")

    return {
        "page": str(page),
        "dir": str(out_dir),
        "student_id": student_id,
        "app_name": payload["app_name"],
        "tables": payload["tables"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成选修管理页面（页面直连网关，助手不代写）")
    parser.add_argument("--out", required=True, help="页面输出目录（须在项目目录 / 当前目录 / 临时目录内）")
    parser.add_argument("--name", default="elective.html", help="页面文件名")
    parser.add_argument("--student-id", default="", help="覆盖语义包 meta.student_id")
    parser.add_argument("--global-class-id", default="TBJ-001", help="全校公共班，默认 TBJ-001")
    parser.add_argument("--pack", default=DEFAULT_PACK)
    parser.add_argument("--template", default=str(TEMPLATE))
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的页面")
    args = parser.parse_args()

    try:
        print(json.dumps(build_page(args), ensure_ascii=False))
        return 0
    except (ToolError, OSError, KeyError) as err:
        emit_error(err)
        return 2


if __name__ == "__main__":
    sys.exit(main())
