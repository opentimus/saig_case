"""数据层回归测试（EAS 教务语义包）：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "timus-app-data" / "scripts"
SKILL = ROOT / "skills" / "timus-app-data"
PACK = SKILL / "references" / "timus-team.yaml"
STUDENT_ALAN = "reczz28azgoSSMDe"  # 二年一班 / 艾伦
sys.path.insert(0, str(SCRIPTS))

from data_tool import query  # noqa: E402
from pack_lib import PackError, is_placeholder, load_pack, validate_value  # noqa: E402


class PackTests(unittest.TestCase):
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
        text = self.pack.read_text(encoding="utf-8").replace('team_code: "EAS"\n', "")
        self.pack.write_text(text, encoding="utf-8")
        with self.assertRaises(PackError):
            load_pack(str(self.pack))

    def test_list_returns_json(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "list", "--app", "EAS")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        app = json.loads(proc.stdout)["apps"][0]
        self.assertEqual(app["app"], "EAS")
        self.assertEqual({table["name"] for table in app["tables"]},
                         {"class", "course", "student", "teacher", "enrollment"})

    def test_resolve_table_exposes_mcp_params(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "table",
                            "--app", "EAS", "--name", "course")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual((data["app_name"], data["table_name"]), ("EAS", "课程信息"))
        self.assertNotIn("platform_table", data)
        self.assertNotIn("platform", data)

    def test_resolve_field_by_platform_alias(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "field",
                            "--app", "EAS", "--table", "course", "--name", "S.课程")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["field"], "course_name")
        self.assertEqual(data["platform_field"], "S.课程")
        self.assertNotIn("platform", data)

    def test_resolve_field_reports_candidates(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "field",
                            "--app", "EAS", "--table", "course", "--name", "班级")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("匹配多个", proc.stderr)

    def test_resolve_rejects_unknown_app(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "resolve", "table",
                            "--app", "NO_SUCH_APP", "--name", "course")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("未知应用", proc.stderr)

    def test_query_accepts_field_alias(self) -> None:
        pack = load_pack(str(self.pack))
        rows = query(pack, "EAS", "student", ["S.班级=二年一班"], ["S.学生"])
        self.assertEqual(len(rows), 6)
        self.assertIn("艾伦", {row["fields"]["student_name"] for row in rows})

    def test_readonly_field_rejected(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                            "--table", "course", "--row", "course_id=X")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("只读", proc.stderr)

    def test_number_field_validated(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                            "--table", "course", "--row", "hours=两课时")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("不是有效数值", proc.stderr)

    def test_add_writes_local_only_and_roundtrip(self) -> None:
        proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                            "--table", "course", "--row", "course_name=测试课程|teacher_id=TJS-011")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertFalse(result["platformWritten"])
        rows = load_pack(str(self.pack))["apps"]["EAS"]["records"]["course"]
        self.assertEqual(rows[result["localRecordIds"][0]]["course_name"], "测试课程")

    def test_invalid_value_rejected(self) -> None:
        for bad in ("坏#值", "坏,值"):
            proc = self._script("add_data.py", "--pack", str(self.pack), "--app", "EAS",
                                "--table", "course", "--row", "course_name=" + bad)
            self.assertEqual(proc.returncode, 2, bad)
            self.assertEqual(proc.stdout, "")


class UtilTests(unittest.TestCase):
    def test_placeholder_and_value_rules(self) -> None:
        self.assertTrue(is_placeholder("TODO_APP"))
        self.assertTrue(is_placeholder("tblDemoTask"))
        self.assertFalse(is_placeholder("S.课程"))
        self.assertEqual(validate_value("  三年一班  "), "三年一班")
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

    def test_set_then_delete_roundtrip(self) -> None:
        changed = self._script("data_tool.py", "--pack", str(self.pack), "set", "--app", "EAS",
                               "--table", "student", "--record", STUDENT_ALAN, "--set", "S.性别=女")
        self.assertEqual(changed.returncode, 0, changed.stderr)
        self.assertEqual(json.loads(changed.stdout)["changed"], {"gender": "女"})

        removed = self._script("data_tool.py", "--pack", str(self.pack), "delete", "--app", "EAS",
                               "--table", "student", "--record", STUDENT_ALAN)
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertNotIn(STUDENT_ALAN, load_pack(str(self.pack))["apps"]["EAS"]["records"]["student"])

    def test_set_rejects_readonly_field(self) -> None:
        proc = self._script("data_tool.py", "--pack", str(self.pack), "set", "--app", "EAS",
                            "--table", "student", "--record", STUDENT_ALAN, "--set", "S.学生ID=TXS-999")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("只读", proc.stderr)

    def test_skill_docs_drop_legacy_task_scripts(self) -> None:
        docs = [(SKILL / "SKILL.md").read_text(encoding="utf-8"),
                (ROOT / "agents" / "elis-timus-expert.md").read_text(encoding="utf-8")]
        for legacy in ("prep_task.py", "point_util.py", "date_util.py", "派活"):
            for text in docs:
                self.assertNotIn(legacy, text)


class CoursePageTests(unittest.TestCase):
    """课程页必须带上写选课记录所需的表名 / 字段，否则创建课程后无法连带写选课记录。"""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_payload_carries_student_and_enrollment_fields(self) -> None:
        script = ROOT / "skills" / "course-management" / "scripts" / "build_course_html.py"
        output = self.dir / "course.html"
        proc = subprocess.run([sys.executable, str(script), "--output", str(output), "--no-cred"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        html = output.read_text(encoding="utf-8")
        payload = json.loads(re.search(r"const DATA = (\{.*?\});", html, re.S).group(1))
        submit = payload["submit"]
        self.assertEqual(submit["student"]["table_name"], "学生信息")
        self.assertEqual(submit["student"]["fields"], {"student_id": "S.学生ID", "class_id": "S.班级ID"})
        self.assertEqual(submit["enrollment"]["table_name"], "选课记录")
        self.assertEqual(submit["enrollment"]["fields"],
                         {"student_id": "S.学生ID", "course_id": "S.课程ID"})
        self.assertEqual(submit["required_elective"], "必修")
        self.assertIn("必修", html)          # 计划人数禁用提示
        self.assertIn("syncCapacity", html)  # 必修自动填充逻辑已随页面下发


if __name__ == "__main__":
    unittest.main()
