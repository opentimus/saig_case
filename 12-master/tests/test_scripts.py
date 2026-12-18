"""数据层与工具函数回归测试：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "timus-app-data" / "scripts"
PACK = ROOT / "skills" / "timus-app-data" / "references" / "timus-team.yaml"
sys.path.insert(0, str(SCRIPTS))

from data_tool import query  # noqa: E402
from pack_lib import PackError, is_placeholder, load_pack, validate_value  # noqa: E402


class PackTests(unittest.TestCase):
    """语义包解析：EAS 应用 + 学生信息表。"""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.pack = Path(self.temp.name) / "pack.yaml"
        shutil.copyfile(PACK, self.pack)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _script(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)

    def test_pack_requires_team_code(self) -> None:
        self.assertEqual(load_pack(str(self.pack))["apps"]["EAS"]["team_code"], "EAS")
        text = self.pack.read_text(encoding="utf-8").replace('    team_code: "EAS"\n', "")
        self.pack.write_text(text, encoding="utf-8")
        with self.assertRaises(PackError):
            load_pack(str(self.pack))

    def test_list_alias_returns_json(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "list", "--app", "EAS")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        apps = json.loads(proc.stdout)["apps"]
        self.assertEqual(apps[0]["app"], "EAS")
        self.assertEqual([t["name"] for t in apps[0]["tables"]], ["student"])

    def test_resolve_exposes_mcp_params(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "table",
                            "--app", "EAS", "--name", "学生信息")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual((data["app_name"], data["table_name"]), ("EAS", "学生信息"))
        self.assertNotIn("platform_table", data)
        self.assertNotIn("platform", data)

    def test_resolve_field_uses_unambiguous_key(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "field",
                            "--app", "EAS", "--table", "student", "--name", "S.楼栋号")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["field"], "building_number")
        self.assertEqual(data["platform_field"], "S.楼栋号")
        self.assertNotIn("platform", data)

    def test_resolve_rejects_unknown_app(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "table",
                            "--app", "NO_SUCH_APP", "--name", "学生信息")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("未知应用", proc.stderr)

    def test_resolve_field_rejects_readonly_write(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                            "--table", "student", "--row", "S.学生ID=X")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("只读", proc.stderr)

    def test_add_writes_local_only_and_roundtrip(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                            "--table", "student", "--row", "S.学生=测试学生")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertFalse(result["platformWritten"])
        pack = load_pack(str(self.pack))
        row = pack["apps"]["EAS"]["records"]["student"][result["localRecordIds"][0]]
        self.assertEqual(row["student_name"], "测试学生")

    def test_query_accepts_field_alias(self) -> None:
        self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                     "--table", "student", "--row", "S.学生=测试学生")
        pack = load_pack(str(self.pack))
        rows = query(pack, "EAS", "student", ["S.学生=测试学生"], ["S.学生"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["fields"]["student_name"], "测试学生")

    def test_copy_by_platform_name(self):
        args = ("--pack", str(self.pack), "--app", "EAS", "--table", "student")
        for options in [("--row", "S.学生=测试学生"), ("--from", "student", "--map", "student_name=S.学生")]:
            proc = self._script("add_data.py", *args, *options)
            self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = query(load_pack(str(self.pack)), "EAS", "student", ["student_name=测试学生"], [])
        self.assertEqual(len(rows), 2)

    def test_invalid_value_rejected(self) -> None:
        for bad in ("坏#值", "坏,值"):
            proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                                "--table", "student", "--row", "S.学生=" + bad)
            self.assertEqual(proc.returncode, 2, bad)
            self.assertEqual(proc.stdout, "")


class UtilTests(unittest.TestCase):
    def test_placeholder_and_value_rules(self) -> None:
        self.assertTrue(is_placeholder("TODO_APP"))
        self.assertTrue(is_placeholder("tblDemoTask"))
        self.assertFalse(is_placeholder("S.学生"))
        self.assertEqual(validate_value("  甲  "), "甲")
        with self.assertRaises(PackError):
            validate_value("甲,乙")


class CliContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.pack = self.dir / "pack.yaml"
        shutil.copyfile(PACK, self.pack)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _script(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)

    def test_add_data_cli_success_and_error_contract(self) -> None:
        good = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                            "--table", "student", "--row", "S.学生=新学生")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertFalse(json.loads(good.stdout)["platformWritten"])

        bad = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                           "--table", "student", "--row", "S.学生=坏#值")
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, "")
        self.assertTrue(bad.stderr)


if __name__ == "__main__":
    unittest.main()
