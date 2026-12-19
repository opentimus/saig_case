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
PAGE_SCRIPT = SCRIPTS / "build_page.py"
APP = "03.SPMP.TIMUS"
TABLE = "缺陷问题"
BARRY_ID = "on_9586d8c62af05dd143b0b1719fce0b35"
sys.path.insert(0, str(SCRIPTS))

import point_util  # noqa: E402
from data_tool import _next_ids  # noqa: E402
from pack_lib import PackError, dump_pack, is_placeholder, load_pack, validate_value  # noqa: E402


class PackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.pack = Path(self.temp.name) / "pack.yaml"
        shutil.copyfile(PACK, self.pack)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _script(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)

    def test_batch_ids_follow_largest_suffix(self):
        self.assertEqual(_next_ids({"rec002": {}, "old999": {}, "other": {}}, 2),
                         ["rec1000", "rec1001"])

    def test_pack_requires_team_code(self) -> None:
        self.assertEqual(load_pack(str(self.pack))["apps"][APP]["team_code"], "SPMP")
        text = self.pack.read_text(encoding="utf-8").replace('team_code: "SPMP"\n', "")
        self.pack.write_text(text, encoding="utf-8")
        with self.assertRaises(PackError):
            load_pack(str(self.pack))

    def test_roles_and_members(self) -> None:
        pack = load_pack(str(self.pack))
        self.assertEqual(pack["apps"][APP]["roles"][TABLE]["bug"], "S.缺陷")
        self.assertEqual(pack["apps"][APP]["members"]["Barry"], BARRY_ID)

    def test_readonly_field_rejected(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", APP,
                            "--table", TABLE, "--row", "S.缺陷ID=X")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("只读", proc.stderr)

    def test_add_writes_local_only_and_roundtrip(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", APP,
                            "--table", TABLE, "--row", "S.缺陷=测试待办")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertFalse(result["platformWritten"])
        row = load_pack(str(self.pack))["apps"][APP]["records"][TABLE][result["localRecordIds"][0]]
        self.assertEqual(row["S.缺陷"], "测试待办")

    def test_invalid_value_rejected(self) -> None:
        for bad in ("坏#值", "坏,值"):
            proc = self._script("add_data.py", "--pack", str(self.pack), "--app", APP,
                                "--table", TABLE, "--row", "S.缺陷=" + bad)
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
        self.assertFalse(is_placeholder("S.缺陷"))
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

    def _write_payload(self, title: str = "确认预览") -> Path:
        path = self.dir / "payload.json"
        path.write_text(json.dumps({"title": title, "columns": [{"key": "name", "label": "名称"}],
                                    "rows": [{"name": "甲"}], "badges": []}, ensure_ascii=False), encoding="utf-8")
        return path

    @unittest.skipUnless(shutil.which("node"), "看板脚本测试需要 Node.js")
    def test_board_interactions(self):
        page = self.dir / "board.html"
        result = self._script(PAGE_SCRIPT.name, "defect", "--output", str(page))
        self.assertEqual(result.returncode, 0, result.stderr)
        script = page.read_text(encoding="utf-8").split("<script>")[-1].split("</script>")[0]
        checks = Path(__file__).with_name("board_checks.js").read_text(encoding="utf-8")
        subprocess.run(["node", "-"], input=checks.replace("// BOARD_SCRIPT", script.rsplit("init();", 1)[0]), text=True, check=True)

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
        good = self._script("add_data.py", "--pack", str(self.pack), "--app", APP,
                            "--table", TABLE, "--row", "S.缺陷=新待办")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertFalse(json.loads(good.stdout)["platformWritten"])

        bad = self._script("add_data.py", "--pack", str(self.pack), "--app", APP,
                           "--table", TABLE, "--row", "S.缺陷=坏#值")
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


class PrepTaskTests(unittest.TestCase):
    """prep_task：平台侧单元与成员覆盖本地缓存，payload 带组织单元。"""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pack = Path(temp.name) / "pack.yaml"
        pack = load_pack(str(PACK))
        app = pack["apps"][APP]
        table = "待办任务"
        roles = {"task": "S.待办", "assignee": "S.负责人", "unit": "S.组织单元"}
        app["tables"][table] = {"id": "test", "platform": {"zh": table}}
        app["roles"][table] = roles
        app["fields"][table] = {f: {"type": "Text", "platform": {"zh": f}} for f in roles.values()}
        self.pack.write_text(dump_pack(pack), encoding="utf-8")

    def _run(self, payload: dict) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / "prep_task.py"), "--pack", str(self.pack)],
                              input=json.dumps(payload, ensure_ascii=False),
                              capture_output=True, text=True)

    def test_unit_and_members_injected(self) -> None:
        proc = self._run({"unit": "TIMUS", "units": ["TIMUS"],
                          "members": {"甲": "on_platform"}, "items": [{"task": "检查字幕", "assignee": "甲"}]})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        field = {item["name"]: item["value"] for item in json.loads(proc.stdout)["payloads"][0]}
        self.assertEqual(field["S.组织单元"][0]["text"], "TIMUS")
        self.assertEqual(field["S.负责人"][0]["id"], "on_platform")

    def test_unknown_unit_exits_2(self) -> None:
        proc = self._run({"unit": "不存在", "units": ["TIMUS"],
                          "items": [{"task": "检查字幕", "assignee": BARRY_ID}]})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("组织单元", proc.stderr)

    def test_missing_unit_exits_2(self) -> None:
        proc = self._run({"items": [{"task": "检查字幕", "assignee": BARRY_ID}]})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("缺少组织单元", proc.stderr)


if __name__ == "__main__":
    unittest.main()
