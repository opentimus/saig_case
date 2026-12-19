"""数据层与工具函数回归测试：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "timus-app-data" / "scripts"
PACK = ROOT / "skills" / "timus-app-data" / "references" / "timus-team.yaml"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "skills/create-project-plan/scripts"))

import build_plan_html

import point_util  # noqa: E402
from cred_util import assert_no_leak  # noqa: E402
from data_tool import query  # noqa: E402
from pack_lib import PackError, is_placeholder, load_pack, platform_field, resolve_app, resolve_table, validate_value  # noqa: E402
from prepare_lib import normalize_plan, plan_row, task_row  # noqa: E402


class UtilTests(unittest.TestCase):
    def test_plan_numbers(self):
        row = dict.fromkeys(build_plan_html.KEYS, "1")
        self.assertEqual(build_plan_html.normalize([row])[0]["第几天开始"], 1)
        for key, value in [("第几天开始", "1.5"), ("优先级", "Infinity"), ("估点", "NaN")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                build_plan_html.normalize([{**row, key: value}])

    def test_point_normalize(self) -> None:
        self.assertEqual(point_util.normalize("6.567")["text"], "6.57")

    def test_point_rejects_non_numeric(self) -> None:
        with self.assertRaises(point_util.PointError):
            point_util.normalize("abc")

    def test_placeholder_and_value_rules(self) -> None:
        self.assertTrue(is_placeholder("TODO_APP"))
        self.assertTrue(is_placeholder("tblDemoTask"))
        self.assertFalse(is_placeholder("S.待办"))
        self.assertEqual(validate_value("  甲  "), "甲")
        with self.assertRaises(PackError):
            validate_value("甲,乙")


class CredTests(unittest.TestCase):
    def test_assert_no_leak_detects_token_and_host(self) -> None:
        with self.assertRaises(ValueError):
            assert_no_leak("token=abc123 page", {"base": "https://gw.example.com", "token": "abc123"})
        with self.assertRaises(ValueError):
            assert_no_leak("gw.example.com", {"base": "https://gw.example.com", "token": "abc123"})

    def test_assert_no_leak_allows_clean_page(self) -> None:
        assert_no_leak("clean page without secrets", {"base": "https://gw.example.com", "token": "abc123"})


class PrepareLibTests(unittest.TestCase):
    """准备脚本抽出的纯函数：空值剔除与字段映射，不读平台也能回归。"""

    PLAN_FIELDS = {"project_id": "S.项目ID", "milestone": "S.里程碑", "task": "S.任务",
                   "point": "S.估点", "day_start": "S.第几天开始", "day_end": "S.第几天结束"}

    def test_plan_row_skips_missing_day_fields(self) -> None:
        valid = {"payloadFieldList": [
            {"name": "S.项目ID", "value": [{"text": "TPJ-1", "type": "text"}]},
            {"name": "S.里程碑", "value": [{"text": "M1", "type": "text"}]},
            {"name": "S.任务", "value": [{"text": "T1", "type": "text"}]},
            {"name": "S.估点", "value": 3},
            {"name": "S.第几天开始", "value": 1},
            {"name": "S.第几天结束", "value": 2},
        ]}
        missing = {"payloadFieldList": [
            {"name": "S.任务", "value": [{"text": "T2", "type": "text"}]},
            {"name": "S.第几天开始", "value": None},
        ]}
        plans = normalize_plan([valid, missing], self.PLAN_FIELDS)
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]["第几天开始"], 1)
        self.assertEqual(plans[0]["第几天结束"], 2)

    def test_task_row_maps_fields(self) -> None:
        fields = {"project_id": "S.项目ID", "milestone": "S.里程碑", "status": "S.任务状态",
                  "task": "S.任务", "point": "S.估点", "start": "S.开始时间", "end": "S.结束时间"}
        raw = {"id": "rec1", "payloadFieldList": [
            {"name": "S.项目ID", "value": [{"text": "TPJ-1", "type": "text"}]},
            {"name": "S.里程碑", "value": [{"text": "M1", "type": "text"}]},
            {"name": "S.任务状态", "value": "进行中"},
            {"name": "S.任务", "value": [{"text": "T1", "type": "text"}]},
            {"name": "S.估点", "value": 2.5},
            {"name": "S.开始时间", "value": "2026-12-01 00:00:00"},
            {"name": "S.结束时间", "value": "2026-12-03 00:00:00"},
        ]}
        row = task_row(raw, fields, "TPJ-1")
        self.assertEqual(row["id"], "rec1")
        self.assertEqual(row["里程碑"], "M1")
        self.assertEqual(row["任务状态"], "进行中")
        self.assertEqual(row["start"], "2026-12-01")
        self.assertEqual(row["估点"], 2.5)

    def test_plan_row_reads_text_day(self) -> None:
        raw = {"payloadFieldList": [
            {"name": "S.第几天开始", "value": [{"text": "3", "type": "text"}]},
            {"name": "S.第几天结束", "value": [{"text": "5", "type": "text"}]},
        ]}
        fields = {"day_start": "S.第几天开始", "day_end": "S.第几天结束"}
        self.assertEqual(plan_row(raw, fields)["第几天开始"], 3)
        self.assertEqual(plan_row(raw, fields)["第几天结束"], 5)


class PackFieldTests(unittest.TestCase):
    def test_fields_resolve_from_pack(self) -> None:
        pack = load_pack(str(PACK), target_app="03.SPMP.TIMUS")
        app = resolve_app(pack, "03.SPMP.TIMUS")
        table = resolve_table(pack, app, "项目计划")
        self.assertEqual(platform_field(pack, app, table, "S.第几天开始"), "S.第几天开始")


if __name__ == "__main__":
    unittest.main()
