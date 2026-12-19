#!/usr/bin/env python3
"""点位安装报告：定位任务、生成变更预览、渲染反馈报告。只读本地 JSON，不写平台。纯标准库。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS_DONE = "已完成"
STATUS_PROGRESS = "进行中"
STATUS_OPTIONS = ("未启动", "进行中", "已完成")
CLOSED_DEFECT_STATUSES = ("已完成", "已验收")

LEVEL_ORDER = {"S": 0, "A": 1, "B+": 2, "B": 3, "C": 4}
DEFAULT_LEVEL = "B"
LEVEL_RULES = (
    ("S", ("安全", "漏电", "短路", "漏水", "渗水", "脱落", "结构", "隐患", "无法通电")),
    ("A", ("返工", "错位", "缺件", "尺寸不符", "无法安装", "无法使用", "破损", "断裂", "松动", "不牢固")),
    ("B+", ("污渍", "色差", "偏差", "局部")),
    ("B", ("划痕", "外观", "标签", "缝隙")),
    ("C", ("建议", "轻微")),
)

TASK_FIELDS = {
    "task_id": "S.任务ID",
    "task": "S.任务",
    "milestone": "S.里程碑",
    "project": "S.项目",
    "assignee": "S.负责人",
    "status": "S.任务状态",
}
DEFECT_FIELDS = {
    "defect_id": "S.缺陷ID",
    "task_id": "S.任务ID",
    "task": "S.任务",
    "project": "S.项目",
    "assignee": "S.负责人",
    "level": "S.问题级别",
    "bug": "S.缺陷",
    "description": "S.描述",
    "status": "S.状态",
}
POINT_STATUSES = ("pass", "issue", "unknown")


class PlanError(Exception):
    """可预期的输入 / 数据错误，走 stderr + exit 2。"""


def fail(message: str) -> None:
    print(json.dumps({"ok": False, "error": message}, ensure_ascii=False), file=sys.stderr)
    raise SystemExit(2)


def value_text(value: Any) -> str:
    """把平台字段值归一为纯文本：兼容字符串、数字、列表、{text|name|value} 结构。"""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "、".join(part for part in (value_text(item) for item in value) if part)
    if isinstance(value, dict):
        for key in ("text", "name", "value"):
            if key in value:
                return value_text(value[key])
        return ""
    return str(value).strip()


def load_json(path: str) -> Any:
    if path == "-":
        raw = sys.stdin.read()
    else:
        file = Path(path).expanduser()
        if not file.is_file():
            raise PlanError("找不到文件：{}".format(file))
        raw = file.read_text(encoding="utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as err:
        raise PlanError("JSON 解析失败（{}）：{}".format(path, err))


def extract_rows(data: Any) -> list[dict[str, Any]]:
    """从 MCP apaas_page_records 响应或简化行数组中取出 rows。"""
    node = data
    if isinstance(node, dict) and isinstance(node.get("data"), dict):
        node = node["data"]
    rows = node.get("rows") if isinstance(node, dict) else node
    if not isinstance(rows, list):
        raise PlanError("缺少 rows：请传入 apaas_page_records 的原始返回或行数组")
    return [row for row in rows if isinstance(row, dict)]


def flatten_row(row: dict[str, Any]) -> dict[str, str]:
    payload = row.get("payloadFieldList")
    if isinstance(payload, list):
        return {str(item.get("name")): value_text(item.get("value"))
                for item in payload if isinstance(item, dict) and item.get("name")}
    fields = row.get("fields")
    if isinstance(fields, dict):
        return {str(key): value_text(value) for key, value in fields.items()}
    return {str(key): value_text(value) for key, value in row.items()
            if key not in ("id", "record_id")}


def normalize_task_id(raw: Any) -> str:
    return "".join(str(raw or "").split()).upper()


def task_view(row: dict[str, Any], mapping: dict[str, str] = TASK_FIELDS) -> dict[str, str]:
    fields = flatten_row(row)
    view = {role: fields.get(name, "") for role, name in mapping.items()}
    view["record_id"] = str(row.get("id") or row.get("record_id") or "")
    return view


def locate_task(records: Any, task_id: str, record_id: str = "") -> dict[str, Any]:
    rows = extract_rows(records)
    if record_id:
        for row in rows:
            if str(row.get("id") or row.get("record_id") or "") == record_id:
                view = task_view(row)
                if task_id and normalize_task_id(view["task_id"]) != normalize_task_id(task_id):
                    raise PlanError("record_id {} 对应任务 {}，与输入任务ID {} 不一致".format(
                        record_id, view["task_id"], task_id))
                return {"status": "found", "task": view}
        raise PlanError("records 中找不到 record_id：{}".format(record_id))
    target = normalize_task_id(task_id)
    if not target:
        raise PlanError("任务ID不能为空")
    hits = [task_view(row) for row in rows if normalize_task_id(task_view(row)["task_id"]) == target]
    if len(hits) == 1:
        return {"status": "found", "task": hits[0]}
    if len(hits) > 1:
        return {"status": "ambiguous", "requested": task_id, "candidates": hits}
    available = [{"task_id": view["task_id"], "task": view["task"]}
                 for view in (task_view(row) for row in rows) if view["task_id"]]
    return {"status": "not_found", "requested": task_id, "available": available[:30]}


def _issue_level(issue: str, explicit: str = "") -> str:
    level = explicit.strip().upper()
    if level:
        if level not in LEVEL_ORDER:
            raise PlanError("点位级别非法：{}（可用 {}）".format(level, " / ".join(LEVEL_ORDER)))
        return level
    for candidate, keywords in LEVEL_RULES:
        if any(word in issue for word in keywords):
            return candidate
    return DEFAULT_LEVEL


def _normalize_points(scan: Any) -> dict[str, list[dict[str, str]]]:
    if not isinstance(scan, dict):
        raise PlanError("scan JSON 应为对象：{images: [...], points: [...]}")
    raw_points = scan.get("points")
    if not isinstance(raw_points, list) or not raw_points:
        raise PlanError("scan.points 不能为空：至少给出一个点位的识别结果")
    images = [str(item).strip() for item in (scan.get("images") or []) if str(item).strip()]
    grouped: dict[str, list[dict[str, str]]] = {key: [] for key in POINT_STATUSES}
    for index, raw in enumerate(raw_points, start=1):
        if not isinstance(raw, dict):
            raise PlanError("第 {} 个点位应为对象".format(index))
        point = str(raw.get("point") or raw.get("label") or raw.get("name") or "").strip()
        location = str(raw.get("location") or "").strip()
        status = str(raw.get("status") or "").strip().lower()
        if status not in POINT_STATUSES:
            raise PlanError("第 {} 个点位 status 非法：{}（可用 pass / issue / unknown）".format(index, status))
        issue = str(raw.get("issue") or "").strip()
        note = str(raw.get("note") or "").strip()
        label = point or location or "点位{}".format(index)
        if status == "issue" and not issue:
            raise PlanError("第 {} 个点位（{}）标记为 issue 但缺少 issue 现象描述".format(index, label))
        item = {"label": label, "location": location, "issue": issue, "note": note,
                "level": _issue_level(issue, str(raw.get("level") or "")) if status == "issue" else ""}
        grouped[status].append(item)
    return {"pass": grouped["pass"], "issue": grouped["issue"], "unknown": grouped["unknown"], "images": images}


def _open_defects(defects: Any, task: dict[str, str]) -> list[dict[str, str]]:
    if defects is None:
        return []
    target = normalize_task_id(task["task_id"])
    result: list[dict[str, str]] = []
    for row in extract_rows(defects):
        fields = flatten_row(row)
        view = {role: fields.get(name, "") for role, name in DEFECT_FIELDS.items()}
        if normalize_task_id(view["task_id"]) != target:
            continue
        if view["status"] in CLOSED_DEFECT_STATUSES:
            continue
        result.append({"defect_id": view["defect_id"], "defect": view["bug"], "status": view["status"]})
    return result


def _defect_draft(task: dict[str, str], issues: list[dict[str, str]], images: list[str]) -> dict[str, Any]:
    level = min((item["level"] for item in issues), key=lambda value: LEVEL_ORDER[value])
    labels: list[str] = []
    for item in issues:
        if item["label"] not in labels:
            labels.append(item["label"])
    shown = "、".join(labels[:3]) + (" 等" if len(labels) > 3 else "")
    title = "点位 {} 安装异常（{} 处）".format(shown, len(issues))
    lines = ["来源：点位安装报告（点位图识别）", "异常点位（{} 处）：".format(len(issues))]
    for index, item in enumerate(issues, start=1):
        line = "{}. {}".format(index, item["label"])
        if item["location"]:
            line += "（{}）".format(item["location"])
        line += "：{}".format(item["issue"])
        if item["note"]:
            line += "（备注：{}）".format(item["note"])
        lines.append(line)
    if images:
        lines.append("识别图片：{}".format("、".join(images)))
    description = "\n".join(lines)
    payload = [
        {"name": DEFECT_FIELDS["task_id"], "value": [{"text": task["task_id"], "type": "text"}]},
        {"name": DEFECT_FIELDS["level"], "value": level},
        {"name": DEFECT_FIELDS["bug"], "value": [{"text": title, "type": "text"}]},
        {"name": DEFECT_FIELDS["description"], "value": [{"text": description, "type": "text"}]},
    ]
    return {"level": level, "title": title, "description": description, "fields": payload}


def build_plan(records: Any, task_id: str, scan: Any, defects: Any = None, record_id: str = "") -> dict[str, Any]:
    located = locate_task(records, task_id, record_id)
    if located["status"] != "found":
        raise PlanError("未唯一定位任务 {}：{}。请先用 locate 核对任务ID / record_id".format(
            task_id, located["status"]))
    task = located["task"]
    grouped = _normalize_points(scan)
    passed, issues, unknown = grouped["pass"], grouped["issue"], grouped["unknown"]
    if not passed and not issues:
        raise PlanError("点位图没有有效识别结果（仅无法判定点位），不生成变更，请重拍点位图或人工确认")

    decision = "in_progress" if issues else "complete"
    target = STATUS_PROGRESS if issues else STATUS_DONE
    warnings: list[str] = []
    status_change = None
    if task["status"] != target:
        status_change = {"field": TASK_FIELDS["status"], "from": task["status"], "to": target}
        if task["status"] == STATUS_DONE and target == STATUS_PROGRESS:
            warnings.append("状态回退：已完成 → 进行中（图上识别到问题）")
    if task["status"] not in STATUS_OPTIONS:
        warnings.append("当前状态「{}」不在已知选项（{}），写入前请核对".format(
            task["status"], " / ".join(STATUS_OPTIONS)))
    if unknown:
        warnings.append("{} 处点位无法判定，未计入结论：{}".format(
            len(unknown), "、".join(item["label"] for item in unknown)))

    existing = _open_defects(defects, task)
    if existing:
        detail = "、".join("{} {}".format(item["defect_id"] or "(无ID)", item["defect"])
                          for item in existing)
        warnings.append("该任务已有未关闭缺陷：{}；确认时请选择「仍新增」或「只更新状态」".format(detail))

    defect = _defect_draft(task, issues, grouped["images"]) if issues else None

    writes: dict[str, Any] = {"status": None, "defect": None}
    if status_change:
        writes["status"] = {
            "table": "任务进度",
            "record_id": task["record_id"],
            "fields": [{"name": TASK_FIELDS["status"], "value": target}],
        }
    if defect:
        writes["defect"] = {"table": "缺陷问题", "fields": defect["fields"]}

    confirm_items: list[str] = []
    if status_change:
        confirm_items.append("修改任务状态：{} → {}".format(status_change["from"], status_change["to"]))
    else:
        confirm_items.append("任务状态不变（保持 {}）".format(task["status"] or "-"))
    if defect:
        confirm_items.append("新增缺陷 1 条（合并 {} 处异常）".format(len(issues)))
    else:
        confirm_items.append("不新增缺陷")

    plan: dict[str, Any] = {
        "task": task,
        "decision": decision,
        "target_status": target,
        "status_change": status_change,
        "points": {
            "pass": len(passed), "issue": len(issues), "unknown": len(unknown),
            "pass_labels": [item["label"] for item in passed],
            "unknown_labels": [item["label"] for item in unknown],
            "images": grouped["images"],
        },
        "defect": defect,
        "existing_open_defects": existing,
        "warnings": warnings,
        "confirm_items": confirm_items,
        "writes": writes,
    }
    plan["preview"] = build_preview(plan)
    return plan


def build_preview(plan: dict[str, Any]) -> str:
    task = plan["task"]
    points = plan["points"]
    change = plan["status_change"]
    defect = plan["defect"]
    lines = [
        "【点位安装报告 · 变更预览】",
        "任务：{} {}".format(task["task_id"], task["task"]),
        "信息：里程碑 {} ｜ 项目 {} ｜ 负责人 {}".format(
            task["milestone"] or "-", task["project"] or "-", task["assignee"] or "-"),
        "当前状态：{}".format(task["status"] or "-"),
        "识别结果：通过 {} 处 ／ 异常 {} 处 ／ 无法判定 {} 处".format(
            points["pass"], points["issue"], points["unknown"]),
    ]
    if change:
        lines.append("状态变更：{} → {}".format(change["from"], change["to"]))
    else:
        lines.append("状态变更：无（保持 {}）".format(task["status"] or "-"))
    if defect:
        lines.append("缺陷草稿（1 条，合并 {} 处异常）：".format(points["issue"]))
        lines.append("- 问题级别：{}".format(defect["level"]))
        lines.append("- 缺陷：{}".format(defect["title"]))
        lines.append("- 描述：")
        lines.extend("  " + line for line in defect["description"].splitlines())
    else:
        lines.append("缺陷草稿：无")
    for warning in plan["warnings"]:
        lines.append("提醒：{}".format(warning))
    lines.append("确认后写入：" + "；".join(plan["confirm_items"]))
    if plan["existing_open_defects"]:
        lines.append("确认时请同时选择：仍新增缺陷 / 只更新状态（不新增缺陷）")
    return "\n".join(lines)


def build_report(plan: Any, result: Any) -> str:
    if not isinstance(plan, dict) or not isinstance(plan.get("task"), dict):
        raise PlanError("plan 文件不是有效的变更计划，请传入 plan_report.py plan 的输出")
    if not isinstance(result, dict):
        raise PlanError("result 应为对象：{status_write, status_after, defect_write, defect_id, errors}")
    task = plan["task"]
    points = plan.get("points") or {}
    change = plan.get("status_change")
    defect = plan.get("defect")
    errors = [str(item).strip() for item in (result.get("errors") or []) if str(item).strip()]
    status_write = str(result.get("status_write") or "skipped")
    defect_write = str(result.get("defect_write") or "skipped")

    lines = [
        "### 点位安装报告 · {} {}".format(task["task_id"], task["task"]),
        "",
        "- 里程碑：{} ｜ 项目：{} ｜ 负责人：{}".format(
            task["milestone"] or "-", task["project"] or "-", task["assignee"] or "-"),
    ]
    conclusion = "安装通过" if plan.get("decision") == "complete" else "识别到问题"
    lines.append("- 识别结论：{}（通过 {} 处 ／ 异常 {} 处 ／ 无法判定 {} 处）".format(
        conclusion, points.get("pass", 0), points.get("issue", 0), points.get("unknown", 0)))
    lines.extend(["", "#### 结果"])

    if change:
        if status_write == "ok":
            after = str(result.get("status_after") or change["to"])
            lines.append("- 任务状态：{} → {}（已写回并回读核对）".format(change["from"], after))
        elif status_write == "failed":
            actual = str(result.get("status_after") or "").strip()
            suffix = "，回读仍为 {}".format(actual) if actual else ""
            lines.append("- 任务状态：{} → {} 写入失败（未生效{}）".format(
                change["from"], change["to"], suffix))
        else:
            lines.append("- 任务状态：保持 {}（未写入，拟改为 {}）".format(
                task["status"] or "-", change["to"]))
    else:
        lines.append("- 任务状态：保持 {}（无需变更）".format(task["status"] or "-"))

    if defect:
        title = defect["title"]
        if defect_write == "ok":
            defect_id = str(result.get("defect_id") or "（回读获取）")
            lines.append("- 缺陷记录：已新增 {}（级别 {}）：{}".format(defect_id, defect["level"], title))
            detail = str(defect.get("description") or "").strip()
            if detail:
                lines.append("  - 描述：")
                lines.extend("    " + line for line in detail.splitlines())
        elif defect_write == "failed":
            lines.append("- 缺陷记录：新增失败（草稿：{}）".format(title))
        else:
            lines.append("- 缺陷记录：未新增（按确认选择跳过；草稿：{}）".format(title))
    else:
        lines.append("- 缺陷记录：无")

    warnings = plan.get("warnings") or []
    if warnings:
        lines.extend(["", "#### 提醒"])
        lines.extend("- {}".format(item) for item in warnings)
    if errors:
        lines.extend(["", "#### 失败项"])
        lines.extend("- {}".format(item) for item in errors)
        lines.extend(["", "下一步：按失败项处理后重新生成报告，不要盲目重试。"])
    elif points.get("unknown"):
        lines.extend(["", "下一步：{} 处点位无法判定，可重拍或人工确认。".format(points["unknown"])])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="点位安装报告：定位 / 预览 / 反馈（只读本地数据）")
    sub = parser.add_subparsers(dest="command", required=True)

    p_locate = sub.add_parser("locate", help="按任务ID定位任务")
    p_locate.add_argument("--records", required=True, help="任务进度查询结果 JSON 文件，- 表示 stdin")
    p_locate.add_argument("--task-id", required=True)
    p_locate.add_argument("--record-id", default="", help="任务ID重复时指定记录 id")

    p_plan = sub.add_parser("plan", help="识别结果 → 变更计划与预览")
    p_plan.add_argument("--records", required=True, help="任务进度查询结果 JSON")
    p_plan.add_argument("--task-id", required=True)
    p_plan.add_argument("--scan", required=True, help="点位识别结果 JSON（images / points）")
    p_plan.add_argument("--defects", default="", help="缺陷问题查询结果 JSON（可选，用于重复提示）")
    p_plan.add_argument("--record-id", default="", help="任务ID重复时指定记录 id")

    p_report = sub.add_parser("report", help="计划 + 写入结果 → 反馈报告")
    p_report.add_argument("--plan", required=True, help="plan 子命令输出的 JSON 文件")
    p_report.add_argument("--result", required=True, help="写入结果 JSON 文件")

    args = parser.parse_args()
    try:
        if args.command == "locate":
            payload = locate_task(load_json(args.records), args.task_id, args.record_id)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        if args.command == "plan":
            defects = load_json(args.defects) if args.defects else None
            plan = build_plan(load_json(args.records), args.task_id, load_json(args.scan),
                              defects, args.record_id)
            print(json.dumps(plan, ensure_ascii=False, indent=2))
            return 0
        report = build_report(load_json(args.plan), load_json(args.result))
        print(json.dumps({"ok": True, "report": report}, ensure_ascii=False, indent=2))
        return 0
    except PlanError as err:
        fail(str(err))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
