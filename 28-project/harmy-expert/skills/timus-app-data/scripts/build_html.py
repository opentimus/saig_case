#!/usr/bin/env python3
"""把 payload 渲染为自包含 HTML 页面。纯标准库。"""
from __future__ import annotations

import argparse
import html
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[2]
DEFAULT_TEMPLATE = HERE.parent / "assets" / "app.html.tpl"


class BuildError(Exception):
    pass


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def render(payload: dict[str, Any], template: str, output: str, force: bool) -> dict[str, Any]:
    """校验 payload 与输出路径，替换模板占位符并写入。"""
    if not isinstance(payload, dict) or not payload.get("title"):
        raise BuildError("payload 须为对象且包含 title")
    text = Path(template).read_text(encoding="utf-8")
    if "__TITLE__" not in text or "__DATA_JSON__" not in text:
        raise BuildError("模板缺少 __TITLE__ 或 __DATA_JSON__ 占位符")
    data = (json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    page = text.replace("__TITLE__", html.escape(str(payload["title"]))).replace("__DATA_JSON__", data)
    target = Path(output).expanduser().resolve()
    roots = (WORKSPACE, Path.cwd().resolve(), Path(tempfile.gettempdir()).resolve())
    if not any(_inside(target, root) for root in roots):
        raise BuildError("输出路径须在项目目录 / 当前目录 / 临时目录内：{}".format(target))
    if target.exists() and not force:
        raise BuildError("输出文件已存在，如需覆盖请加 --force：{}".format(target))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return {"output": str(target), "rows": len(payload.get("rows", []))}


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 Timus 数据页面")
    parser.add_argument("--payload", required=True, help="页面数据 JSON")
    parser.add_argument("--output", required=True, help="输出 HTML 路径（须在项目目录 / 当前目录 / 临时目录内）")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="模板路径")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的输出文件")
    args = parser.parse_args()
    try:
        payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
        result = render(payload, args.template, args.output, args.force)
    except (BuildError, OSError, json.JSONDecodeError) as err:
        print(str(err), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
