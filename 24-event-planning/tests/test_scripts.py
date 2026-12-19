"""数据层与工具函数回归测试：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "timus-app-data" / "scripts"
ZUO_ID = "on_85bdcd480c70cef548ef0408c7057e75"  # 测试语义包 records.member 中「左左」的 open_id

# 数据层测试自带最小合法语义包，不依赖生产包的业务数据（应用 / 表 / 成员会随项目变化）。
TEST_PACK = """# 测试用语义包
schema_version: "1.0.0"
connector: timus-runtime

apps:
  TODO:
    team_code: TODO
    language: zh
    tables:
      member:
        id: tblTestMember
        platform: {zh: 成员}
      task:
        id: tblTestTask
        platform: {zh: 待办}
    fields:
      member:
        sys.member_id:
          type: AutoNumber@read_only
          platform: {zh: S.成员ID}
        sys.member_name:
          type: Text
          platform: {zh: S.成员名}
        S.角色:
          type: Text
          platform: {zh: S.角色}
        sys.open_id:
          type: Text
          platform: {zh: S.OpenID}
      task:
        sys.task:
          type: Text
          platform: {zh: S.待办}
    records:
      member:
        recTest01:
          sys.member_id: "1"
          sys.member_name: 左左
          S.角色: 财务
          sys.open_id: on_85bdcd480c70cef548ef0408c7057e75
      task: {}
"""

sys.path.insert(0, str(SCRIPTS))

import point_util  # noqa: E402
from data_tool import query, _validate_type, _next_ids  # noqa: E402
from pack_lib import PackError, is_placeholder, load_pack, validate_value  # noqa: E402


class PackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.pack = Path(self.temp.name) / "pack.yaml"
        self.pack.write_text(TEST_PACK, encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _script(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)

    def test_next_ids(self):
        self.assertEqual(_next_ids({}, 1), ["rec001"])
        self.assertEqual(_next_ids({"old999": {}, "rec002": {}}, 2), ["rec1000", "rec1001"])

    def test_field_types(self):
        _validate_type("DateTime", "2024-02-29 23:59:59", "时间")
        for kind, value in [("DateTime", "2025-02-29 10:00:00"),
                            ("Number", "NaN"), ("Number", "Infinity")]:
            with self.subTest(value=value), self.assertRaises(PackError):
                _validate_type(kind, value, "字段")

    def test_pack_requires_team_code(self) -> None:
        self.assertEqual(load_pack(str(self.pack))["apps"]["TODO"]["team_code"], "TODO")
        text = self.pack.read_text(encoding="utf-8").replace("team_code: TODO\n", "")
        self.pack.write_text(text, encoding="utf-8")
        with self.assertRaises(PackError):
            load_pack(str(self.pack))

    def test_query_accepts_field_alias(self) -> None:
        pack = load_pack(str(self.pack))
        rows = query(pack, "TODO", "member", ["S.角色=财务"], ["sys.member_name"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["fields"]["sys.member_name"], "左左")

    def test_readonly_field_rejected(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "TODO",
                            "--table", "member", "--row", "sys.member_id=X")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("只读", proc.stderr)

    def test_add_writes_local_only_and_roundtrip(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "TODO",
                            "--table", "task", "--row", "sys.task=测试待办")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertFalse(result["platformWritten"])
        row = load_pack(str(self.pack))["apps"]["TODO"]["records"]["task"][result["localRecordIds"][0]]
        self.assertEqual(row["sys.task"], "测试待办")

    def test_invalid_value_rejected(self) -> None:
        for bad in ("坏#值", "坏,值"):
            proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "TODO",
                                "--table", "task", "--row", "sys.task=" + bad)
            self.assertEqual(proc.returncode, 2, bad)
            self.assertEqual(proc.stdout, "")


class UtilTests(unittest.TestCase):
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


class CliContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.pack = self.dir / "pack.yaml"
        self.pack.write_text(TEST_PACK, encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _script(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)

    def _write_payload(self, title: str = "确认预览") -> Path:
        path = self.dir / "payload.json"
        path.write_text(json.dumps({"title": title, "columns": [{"key": "name", "label": "名称"}],
                                    "rows": [{"name": "甲"}], "badges": []}, ensure_ascii=False), encoding="utf-8")
        return path

    def test_build_html_renders_and_escapes(self) -> None:
        payload = self._write_payload("</script><b>标题</b>")
        output = self.dir / "page.html"
        proc = self._script("build_html.py", "--payload", str(payload), "--output", str(output))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        text = output.read_text(encoding="utf-8")
        self.assertIn("<\\/script", text)
        self.assertNotIn("__DATA_JSON__", text)
        self.assertEqual(json.loads(proc.stdout)["rows"], 1)

    def test_build_html_rejects_outside_output_and_overwrite(self) -> None:
        payload = self._write_payload()
        outside = Path("/etc/timus_agent_template_review.html")
        proc = self._script("build_html.py", "--payload", str(payload), "--output", str(outside))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("输出路径", proc.stderr)

        output = self.dir / "page.html"
        output.write_text("existing", encoding="utf-8")
        args = ("--payload", str(payload), "--output", str(output))
        self.assertEqual(self._script("build_html.py", *args).returncode, 2)
        forced = self._script("build_html.py", *args, "--force")
        self.assertEqual(forced.returncode, 0, forced.stderr)

    def test_build_html_rejects_template_without_placeholders(self) -> None:
        payload = self._write_payload()
        template = self.dir / "bad.tpl"
        template.write_text("<html></html>", encoding="utf-8")
        proc = self._script("build_html.py", "--payload", str(payload), "--output",
                            str(self.dir / "page.html"), "--template", str(template))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("占位符", proc.stderr)

    def test_add_data_cli_success_and_error_contract(self) -> None:
        good = self._script("add_data.py", "--pack", str(self.pack), "--app", "TODO",
                            "--table", "task", "--row", "sys.task=新待办")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertFalse(json.loads(good.stdout)["platformWritten"])

        bad = self._script("add_data.py", "--pack", str(self.pack), "--app", "TODO",
                           "--table", "task", "--row", "sys.task=坏#值")
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, "")
        self.assertTrue(bad.stderr)

    def test_util_cli_minimal_paths(self) -> None:
        points = self._script("point_util.py", "6.567")
        self.assertEqual(points.returncode, 0, points.stderr)
        self.assertEqual(json.loads(points.stdout)["text"], "6.57")

        days = self._script("date_util.py", "batch", "--start-date", "2026-01-01",
                            "--task", "甲|1|2")
        self.assertEqual(days.returncode, 0, days.stderr)
        item = json.loads(days.stdout)["items"][0]
        self.assertEqual((item["start_date"], item["end_date"]), ("2026-01-01", "2026-01-02"))
        self.assertEqual(set(item), {"task", "start_date", "end_date"})

    def test_date_batch_rejects_missing_task(self) -> None:
        proc = self._script("date_util.py", "batch", "--start-date", "2026-01-01")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--task", proc.stderr)


if __name__ == "__main__":
    unittest.main()

