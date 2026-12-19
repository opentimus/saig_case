#!/usr/bin/env python3
"""生成任务进度管理页面（甘特图 + 导入计划 + 直连写入）。

页面点保存后自行直连网关：
- 已有记录走 record/edit（record:{id, payloadFieldList}）
- 导入新增走 record/add（record:{payloadFieldList}）
- 切换项目走 record/page 按需分页读取
令牌写同目录 timus-cred.js（600），HTML 不含令牌，可安全分享。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "timus-app-data" / "scripts"))
from cred_util import assert_no_leak, cred_path, write_cred  # noqa: E402
from pack_lib import load_pack, resolve_app  # noqa: E402
from timus_config import read_connector  # noqa: E402

SKILL = Path(__file__).resolve().parents[1]
TPL = SKILL / "assets" / "progress.html.tpl"
PACK = Path(__file__).resolve().parents[2] / "timus-app-data" / "references" / "timus-team.yaml"
ADD_PATH = "/api/lowcode/normal/dify/app/table/record/add"
EDIT_PATH = "/api/lowcode/normal/dify/app/table/record/edit"
REMOVE_PATH = "/api/lowcode/normal/dify/app/table/record/delete"
PAGE_PATH = "/api/lowcode/normal/dify/app/table/record/page"
DEFAULT_RELAY_PORT = 47832


def build(input_path: str, output: str, relay_port: int = DEFAULT_RELAY_PORT,
          app: str = "03.SPMP.TIMUS") -> dict:
    data = json.loads(Path(input_path).read_text(encoding="utf-8"))
    for key in ("projects", "rows", "plans", "status_options"):
        if key not in data:
            raise ValueError("输入 JSON 缺少 {}".format(key))
    # 平台 appName 必须是语义包的 team_code（组织编码），应用名会被网关判为 team_not_found。
    pack = load_pack(str(PACK), target_app=app)
    app_name = str(pack["apps"][resolve_app(pack, app)]["team_code"])
    return render_page(data, Path(output), relay_port, app_name)


def render_html(data: dict, relay_port: int, app_name: str, config: dict) -> str:
    payload = {
        "projects": data["projects"], "rows": data["rows"], "plans": data["plans"],
        "status_options": data["status_options"],
        "selected_project": str(data.get("selected_project") or ""),
        "start_date": str(data.get("start_date") or ""),
        "fields": data.get("fields") or {},
        "stats": data.get("stats") or {},
        "prefill": data.get("prefill") or None,
    }
    embedded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    embedded = (embedded.replace("&", "\\u0026").replace("<", "\\u003c")
                .replace(">", "\\u003e").replace("</", "<\\/"))

    conf = {"base": "", "token": "", "relay": "http://127.0.0.1:{}/relay".format(relay_port),
            "app": app_name, "taskTable": "任务进度", "planTable": "项目计划", "projectTable": "签约项目",
            "addPath": ADD_PATH, "editPath": EDIT_PATH, "removePath": REMOVE_PATH, "pagePath": PAGE_PATH}
    conf_text = json.dumps(conf, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    template = TPL.read_text(encoding="utf-8")
    rendered = (template.replace("__CONF__", conf_text)
                .replace("__PLAN_DATA__", embedded)
                .replace("__START_DATE__", html.escape(payload["start_date"])))

    assert_no_leak(rendered, config)
    return rendered


def render_page(data: dict, target: Path, relay_port: int, app_name: str) -> dict:
    rendered = render_html(data, relay_port, app_name, read_connector())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(rendered, encoding="utf-8")
    os.chmod(target, 0o644)
    cred = write_cred(cred_path(target.parent), relay_port)
    return {"html": str(target), "cred": cred["cred"], "projects": len(data["projects"]),
            "rows": len(data["rows"]), "plans": len(data["plans"]),
            "prefilled": len((data.get("prefill") or {}).get("rows") or [])}


def main() -> None:
    parser = argparse.ArgumentParser(description="生成任务进度管理页面")
    parser.add_argument("--input", required=True, help="输入 JSON 路径：{projects, rows, plans, status_options, selected_project, start_date}")
    parser.add_argument("--output", required=True, help="输出 HTML 路径")
    parser.add_argument("--app", default="03.SPMP.TIMUS", help="平台 app_name")
    parser.add_argument("--relay-port", type=int, default=DEFAULT_RELAY_PORT, help="预览 CSP 转发器端口")
    args = parser.parse_args()
    print(json.dumps(build(args.input, args.output, args.relay_port, args.app), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
