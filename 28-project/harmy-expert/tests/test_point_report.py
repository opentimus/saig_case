"""点位安装报告脚本回归：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "point-install-report" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import plan_report  # noqa: E402


def _task_row(record_id: str, task_id: str, task: str, status: str) -> dict:
    return {
        "id": record_id,
        "payloadFieldList": [
            {"name": "S.任务ID", "value": task_id},
            {"name": "S.任务", "value": [{"text": task, "type": "text"}]},
            {"name": "S.里程碑", "value": [{"text": "基础框架", "type": "text"}]},
            {"name": "S.项目", "value": {"type": 1, "value": [{"text": "珠宝放心买-V1", "type": "text"}]}},
            {"name": "S.负责人", "value": [{"name": "Barry", "id": "on_x"}]},
            {"name": "S.任务状态", "value": status},
        ],
    }


RECORDS = {"data": {"rows": [
    _task_row("rec1", "TSK-008", "功能范围确认", "进行中"),
    _task_row("rec2", "TSK-009", "实施计划输出", "已完成"),
    _task_row("rec3", "TSK-010", "技术选型", "未启动"),
], "total": 3}}
DEFECTS = {"data": {"rows": [{
    "id": "recd1",
    "payloadFieldList": [
        {"name": "S.缺陷ID", "value": [{"text": "TIS-001", "type": "text"}]},
        {"name": "S.任务ID", "value": [{"text": "TSK-008", "type": "text"}]},
        {"name": "S.缺陷", "value": [{"text": "既有缺陷", "type": "text"}]},
        {"name": "S.状态", "value": "处理中"},
    ],
}]}}


class PlanReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write(self, name: str, payload) -> str:
        path = self.dir / name
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def _script(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / "plan_report.py"), *args],
                              capture_output=True, text=True)

    def test_locate_found_missing_and_case_insensitive(self):
        self.assertEqual(plan_report.locate_task(RECORDS, " tsk-008 ")["task"]["record_id"], "rec1")
        missing = plan_report.locate_task(RECORDS, "TSK-999")
        self.assertEqual(missing["status"], "not_found")
        self.assertEqual([item["task_id"] for item in missing["available"]], ["TSK-008", "TSK-009", "TSK-010"])
        duplicated = {"rows": [RECORDS["data"]["rows"][0], _task_row("rec9", "TSK-008", "重复任务", "未启动")]}
        self.assertEqual(plan_report.locate_task(duplicated, "TSK-008")["status"], "ambiguous")

    def test_plan_all_pass_marks_done_without_defect(self):
        scan = {"images": ["a.jpg"], "points": [
            {"point": "P-01", "location": "客厅", "status": "pass"},
            {"point": "P-02", "status": "unknown"},
        ]}
        plan = plan_report.build_plan(RECORDS, "TSK-008", scan)
        self.assertEqual(plan["decision"], "complete")
        self.assertEqual(plan["status_change"], {"field": "S.任务状态", "from": "进行中", "to": "已完成"})
        self.assertIsNone(plan["defect"])
        self.assertIsNone(plan["writes"]["defect"])
        self.assertEqual(plan["writes"]["status"]["fields"], [{"name": "S.任务状态", "value": "已完成"}])
        self.assertTrue(any("无法判定" in item for item in plan["warnings"]))
        self.assertIn("进行中 → 已完成", plan["preview"])

    def test_plan_issues_merge_into_single_defect_and_hint_open_defects(self):
        scan = {"images": ["a.jpg", "b.jpg"], "points": [
            {"point": "P-01", "status": "pass"},
            {"point": "P-03", "location": "客厅东墙", "status": "issue", "issue": "松动"},
            {"point": "P-05", "location": "阳台", "status": "issue", "issue": "漏水隐患", "note": "靠窗"},
        ]}
        plan = plan_report.build_plan(RECORDS, "TSK-008", scan, DEFECTS)
        self.assertEqual(plan["target_status"], "进行中")
        self.assertIsNone(plan["status_change"])
        self.assertEqual(plan["defect"]["level"], "S")
        self.assertEqual(plan["defect"]["title"], "点位 P-03、P-05 安装异常（2 处）")
        self.assertIn("1. P-03（客厅东墙）：松动", plan["defect"]["description"])
        self.assertIn("2. P-05（阳台）：漏水隐患（备注：靠窗）", plan["defect"]["description"])
        self.assertEqual(len(plan["writes"]["defect"]["fields"]), 4)
        self.assertEqual(plan["existing_open_defects"][0]["defect_id"], "TIS-001")
        self.assertTrue(any("已有未关闭缺陷" in item for item in plan["warnings"]))
        # 当前已是目标状态：不产生状态写入
        self.assertIsNone(plan["writes"]["status"])

    def test_plan_completed_task_with_issue_warns_regression(self):
        scan = {"points": [{"point": "P-01", "status": "issue", "issue": "错位"}]}
        plan = plan_report.build_plan(RECORDS, "TSK-009", scan)
        self.assertEqual(plan["status_change"]["from"], "已完成")
        self.assertEqual(plan["status_change"]["to"], "进行中")
        self.assertTrue(any("状态回退" in item for item in plan["warnings"]))
        self.assertEqual(plan["defect"]["level"], "A")

    def test_plan_without_valid_points_fails(self):
        scan = {"points": [{"point": "P-01", "status": "unknown"}]}
        with self.assertRaises(plan_report.PlanError):
            plan_report.build_plan(RECORDS, "TSK-008", scan)
        scan = {"points": [{"point": "P-01", "status": "issue"}]}
        with self.assertRaises(plan_report.PlanError):
            plan_report.build_plan(RECORDS, "TSK-008", scan)

    def test_cli_plan_and_report_roundtrip(self):
        records = self._write("records.json", RECORDS)
        scan = self._write("scan.json", {"images": ["a.jpg"], "points": [
            {"point": "P-03", "status": "issue", "issue": "缺件"},
        ]})
        proc = self._script("plan", "--records", records, "--task-id", "TSK-010", "--scan", scan)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        plan = json.loads(proc.stdout)
        plan_path = self._write("plan.json", plan)
        result = self._write("result.json", {
            "status_write": "ok", "status_after": "进行中",
            "defect_write": "ok", "defect_id": "TIS-002", "errors": [],
        })
        proc = self._script("report", "--plan", plan_path, "--result", result)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)["report"]
        self.assertIn("任务状态：未启动 → 进行中（已写回并回读核对）", report)
        self.assertIn("已新增 TIS-002（级别 A）", report)
        self.assertIn("缺件", report)

    def test_report_surfaces_failures(self):
        plan = plan_report.build_plan(RECORDS, "TSK-010", {
            "points": [{"point": "P-03", "status": "issue", "issue": "松动"}]})
        report = plan_report.build_report(plan, {
            "status_write": "failed", "status_after": "未启动", "defect_write": "failed",
            "errors": ["edit 403 traceId=abc"],
        })
        self.assertIn("写入失败（未生效，回读仍为 未启动）", report)
        self.assertIn("新增失败", report)
        self.assertIn("edit 403 traceId=abc", report)
        self.assertIn("不要盲目重试", report)


if __name__ == "__main__":
    unittest.main()
