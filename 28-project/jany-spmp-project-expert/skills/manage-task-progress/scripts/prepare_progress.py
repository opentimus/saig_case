#!/usr/bin/env python3
"""生成任务进度页输入。默认选择首个进行中项目，任务和计划由页面按需读取。"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SCRIPTS = pathlib.Path(__file__).resolve().parents[2] / "timus-app-data" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import timus_api  # noqa: E402
from pack_lib import load_pack, platform_field, resolve_app, resolve_table  # noqa: E402

DEFAULT_APP = "03.SPMP.TIMUS"
STATUS_FALLBACK = ["未启动", "进行中", "已完成"]
PACK = SCRIPTS.parent / "references" / "timus-team.yaml"

# 逻辑键 → 语义包字段名；平台标识统一由语义包 platform 映射，不在脚本里写死。
LOGICAL_FIELDS = {
    "project": {"id": "S.项目ID", "name": "S.项目", "status": "S.状态", "unit": "S.交付单元"},
    "task": {
        "project_id": "S.项目ID", "milestone": "S.里程碑", "status": "S.任务状态",
        "task": "S.任务", "point": "S.估点", "start": "S.开始时间", "end": "S.结束时间",
        "owner": "S.负责人", "risk": "S.风险系数",
    },
    "plan": {
        "project_id": "S.项目ID", "milestone": "S.里程碑", "task": "S.任务",
        "point": "S.估点", "day_start": "S.第几天开始", "day_end": "S.第几天结束",
    },
}


def relay_ok(port: int, timeout: float = 0.5) -> bool:
    """只有本项目的转发器才会回应 /ping，避免把别的程序占用端口误判成已就绪。"""
    try:
        with urllib.request.urlopen("http://127.0.0.1:{}/ping".format(port), timeout=timeout) as resp:
            return bool(json.loads(resp.read().decode() or "{}").get("ok"))
    except Exception:
        return False


def resolve_fields(pack: dict, app: str, table: str, logical: dict[str, str]) -> dict[str, str]:
    resolved = resolve_table(pack, app, table)
    return {key: platform_field(pack, app, resolved, field) for key, field in logical.items()}


def lookup_text(value) -> str:
    """Lookup / Formula 字段是 {"type":..,"value":[{text}]}，比纯 Text 多一层。"""
    if isinstance(value, dict):
        return timus_api.text(value.get("value"))
    return timus_api.text(value)


def prepare(app: str, project: str, *, prefetch: bool):
    warnings: list[str] = []
    pack = load_pack(str(PACK), target_app=app)
    app = resolve_app(pack, app)
    app_name = str(pack["apps"][app]["team_code"])
    fproj = resolve_fields(pack, app, "签约项目", LOGICAL_FIELDS["project"])
    ftask = resolve_fields(pack, app, "任务进度", LOGICAL_FIELDS["task"])
    fplan = resolve_fields(pack, app, "项目计划", LOGICAL_FIELDS["plan"])

    task_fields = list(ftask.values())
    project_fields = [fproj["id"], fproj["name"], fproj["unit"]]

    def fetch_projects():
        return timus_api.fetch_all(app_name, "签约项目",
                                   [{"name": fproj["status"], "value": "进行中"}], project_fields)

    if prefetch:
        with ThreadPoolExecutor(max_workers=1) as pool:
            tasks = pool.submit(timus_api.fetch_all, app_name, "任务进度", [], task_fields)
            project_rows = fetch_projects()
            task_rows = tasks.result()
    else:
        project_rows = fetch_projects()
        task_rows = []

    projects = [
        {"id": timus_api.text(timus_api.get_field(r, fproj["id"])),
         "name": timus_api.text(timus_api.get_field(r, fproj["name"])),
         "unit": lookup_text(timus_api.get_field(r, fproj["unit"]))}
        for r in project_rows
    ]
    projects = [p for p in projects if p["id"]]
    if not projects:
        print(json.dumps({"error": "没有进行中的签约项目"}, ensure_ascii=False))
        sys.exit(2)

    by_project = {}
    for row in task_rows:
        pid = timus_api.text(timus_api.get_field(row, ftask["project_id"]))
        by_project.setdefault(pid, []).append(row)
    counts = {p["id"]: len(by_project.get(p["id"], ())) for p in projects}

    selected = project.strip()
    if selected and selected not in counts:
        warnings.append("项目 {} 不在进行中列表，已改为自动选中".format(selected))
        selected = ""
    if not selected:
        selected = min(counts, key=lambda pid: (-counts[pid], pid)) if prefetch else projects[0]["id"]
        if prefetch and not counts[selected]:
            warnings.append("所有进行中项目都还没有任务进度，先「导入计划」建条")

    payload = {
        "projects": projects,
        "rows": [],
        "plans": [],
        "status_options": list(STATUS_FALLBACK),
        "selected_project": selected,
        "start_date": "",
        "fields": {"project_id": fproj["id"], "task": ftask, "plan": fplan},
        "stats": {},
    }
    if prefetch:
        payload["prefill"] = {"project": selected, "rows": by_project.get(selected, [])}
    return app_name, payload, counts, warnings


def main() -> None:
    parser = argparse.ArgumentParser(description="组装任务进度页面输入 JSON")
    parser.add_argument("--output", required=True, help="输入 JSON 输出路径")
    parser.add_argument("--project", default="", help="预选项目 ID；默认首个进行中项目")
    parser.add_argument("--app", default=DEFAULT_APP)
    parser.add_argument("--relay-port", type=int, default=47832)
    args = parser.parse_args()

    _, payload, _, warnings = prepare(args.app, args.project, prefetch=False)
    projects = payload["projects"]
    selected = payload["selected_project"]
    target = pathlib.Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    selected_name = next((p["name"] for p in projects if p["id"] == selected), "")
    print(json.dumps({
        "input": str(target),
        "selected_project": selected,
        "selected_name": selected_name,
        "projects": len(projects),
        "rows": 0,
        "plans": 0,
        "plans_skipped": 0,
        "warnings": warnings,
        "relay_port": args.relay_port,
        "relay_running": relay_ok(args.relay_port),
    }, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # 不打印令牌，只给通用错误
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
