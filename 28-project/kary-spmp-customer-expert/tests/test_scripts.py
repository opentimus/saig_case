"""数据层与工具函数回归测试：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "timus-app-data" / "scripts"
PACK = ROOT / "skills" / "timus-app-data" / "references" / "timus-team.yaml"
sys.path.insert(0, str(SCRIPTS))

from pack_lib import (  # noqa: E402
    PackError, field_options, field_type, is_placeholder, load_pack,
    platform_field, role_field, validate_value,
)

APP = "03.SPMP.TIMUS"

class UtilTests(unittest.TestCase):
    def test_placeholder_and_value_rules(self) -> None:
        self.assertTrue(is_placeholder("TODO_APP"))
        self.assertTrue(is_placeholder("tblDemoTask"))
        self.assertFalse(is_placeholder("S.待办"))
        self.assertEqual(validate_value("  甲  "), "甲")
        with self.assertRaises(PackError):
            validate_value("甲,乙")


class PackTests(unittest.TestCase):
    def test_field_platform_defaults_to_field_name(self) -> None:
        pack = load_pack(str(PACK), "SPMP", ("客户关系",))
        self.assertEqual(platform_field(pack, APP, "客户关系", "S.客户"), "S.客户")

    def test_unknown_field_rejected(self) -> None:
        pack = load_pack(str(PACK), "SPMP", ("客户关系",))
        with self.assertRaises(PackError):
            platform_field(pack, APP, "客户关系", "S.不存在")


class RoleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.pack = load_pack(str(PACK), "SPMP")

    def test_role_resolves_platform_field(self) -> None:
        self.assertEqual(role_field(self.pack, APP, "客户关系", "customer_id"), "S.客户ID")
        self.assertEqual(role_field(self.pack, APP, "签约项目", "unit_id"), "S.交付单元ID")

    def test_missing_role_rejected_unless_optional(self) -> None:
        with self.assertRaises(PackError):
            role_field(self.pack, APP, "客户关系", "nope")
        self.assertEqual(role_field(self.pack, APP, "客户关系", "nope", required=False), "")

    def test_single_select_options(self) -> None:
        self.assertEqual(field_options(self.pack, APP, "客户关系", "status"), ["正常", "公海", "对接中"])
        self.assertEqual(field_options(self.pack, APP, "签约项目", "status"), ["进行中", "已结束"])
        self.assertEqual(field_options(self.pack, APP, "客户关系", "customer"), [])

    def test_read_only_type_detected(self) -> None:
        self.assertTrue(field_type(self.pack, APP, "客户关系", "customer_id").endswith("@read_only"))
        self.assertEqual(field_type(self.pack, APP, "签约项目", "project"), "Text")
        self.assertEqual(field_type(self.pack, APP, "客户关系", "nope"), "")


if __name__ == "__main__":
    unittest.main()
