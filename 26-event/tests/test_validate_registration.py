"""报名校验脚本回归测试：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "event-planning" / "scripts" / "validate_registration.py"


def run(args: list[str], stdin: str = "") -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin, capture_output=True, text=True, check=False,
    )
    return proc.returncode, json.loads(proc.stdout)


class ValidateRegistrationTests(unittest.TestCase):
    def test_single_row_defaults_activity(self):
        code, out = run(["--activity", "春季分享会", "--name", " 张三 ", "--contact", "13800000000"])
        self.assertEqual(code, 0)
        self.assertTrue(out["ok"])
        self.assertEqual(out["rows"], [{"name": "张三", "contact": "13800000000", "activity": "春季分享会"}])
        self.assertEqual(out["warnings"], [])

    def test_batch_stdin_and_activity_override(self):
        payload = json.dumps([{"name": "李四", "contact": "a@b.com", "activity": "秋季沙龙"}])
        code, out = run(["--activity", "春季分享会", "--input", "-"], stdin=payload)
        self.assertEqual(code, 0)
        self.assertEqual(out["rows"][0]["activity"], "秋季沙龙")
        self.assertEqual(out["rows"][0]["contact"], "a@b.com")

    def test_missing_fields_fail(self):
        payload = json.dumps([{"name": "", "contact": "13800000000"}, {"name": "王五", "contact": ""}])
        code, out = run(["--activity", "春季分享会", "--input", "-"], stdin=payload)
        self.assertEqual(code, 2)
        self.assertFalse(out["ok"])
        self.assertEqual(out["rows"], [])
        self.assertEqual(len(out["errors"]), 2)

    def test_control_chars_rejected(self):
        code, out = run(["--activity", "春季分享会", "--name", "张三\n李四", "--contact", "13800000000"])
        self.assertEqual(code, 2)
        self.assertTrue(any("控制字符" in e for e in out["errors"]))

    def test_contact_format_warning_only(self):
        code, out = run(["--activity", "春季分享会", "--name", "张三", "--contact", "010-12345678"])
        self.assertEqual(code, 0)
        self.assertEqual(len(out["warnings"]), 1)
        self.assertIn("010-12345678", out["warnings"][0])

    def test_bad_json_input(self):
        code, out = run(["--activity", "春季分享会", "--input", "-"], stdin="{not json")
        self.assertEqual(code, 2)
        self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()
