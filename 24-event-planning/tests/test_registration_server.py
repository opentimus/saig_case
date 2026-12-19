"""报名后端模板（Node）回归测试：python3 -m unittest discover -s tests -v

无 Node 环境时自动跳过。只测试纯函数与模块导出，不启动端口、不写云端。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "skills" / "event-planning" / "assets" / "registration-server" / "server.js"
NODE = shutil.which("node")


def node_run(js: str, activity: str = "春季分享会") -> dict:
    env = dict(os.environ, ACTIVITY=activity)
    code = f"const s = require({json.dumps(str(SERVER))});\nconst out = (() => {{ {js} }})();\nconsole.log(JSON.stringify(out));"
    proc = subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=False, env=env)
    if proc.returncode != 0:
        raise AssertionError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout.strip().splitlines()[-1])


@unittest.skipUnless(NODE, "需要 Node.js 才能测试后端模板")
class RegistrationServerTests(unittest.TestCase):
    def test_validate_ok_and_activity_from_env(self):
        out = node_run(
            "const v = s.validateRegistration({name: ' 张三 ', contact: '13800000000'});"
            "return {name: v.record.name, contact: v.record.contact, activity: v.record.activity, warning: v.warning};"
        )
        self.assertEqual(out, {"name": "张三", "contact": "13800000000", "activity": "春季分享会", "warning": ""})

    def test_validate_ignores_client_activity(self):
        out = node_run("return s.validateRegistration({name: '张三', contact: 'a@b.com', activity: '伪造活动'}).record.activity;")
        self.assertEqual(out, "春季分享会")

    def test_validate_errors(self):
        out = node_run(
            "const v = s.validateRegistration;"
            "return [v({name: '', contact: '13800000000'}).error.code,"
            " v({name: '张三', contact: ''}).error.code,"
            " v({name: 'a'.repeat(33), contact: '13800000000'}).error.code,"
            " v({name: '张三\\n李四', contact: '13800000000'}).error.code,"
            " v({name: '张三', contact: '1'.repeat(65)}).error.code,"
            " v({name: '张三', contact: '138\\t00000000'}).error.code,"
            " v(null).error.code, v([]).error.code];"
        )
        self.assertEqual(out, [
            "invalid_name", "invalid_contact", "invalid_name", "invalid_name",
            "invalid_contact", "invalid_contact", "invalid_request", "invalid_request",
        ])

    def test_validate_contact_warning_only(self):
        out = node_run(
            "const v = s.validateRegistration;"
            "return [v({name: '张三', contact: '010-12345678'}).warning.length > 0,"
            " v({name: '张三', contact: 'a@b.com'}).warning,"
            " v({name: '张三', contact: '13800000000'}).warning];"
        )
        self.assertEqual(out, [True, "", ""])

    def test_extract_record_id(self):
        out = node_run(
            "return [s.extractRecordId({data: 'reczz28nMHffFZ3X', traceId: '-'}),"
            " s.extractRecordId({data: {id: 'recA'}}),"
            " s.extractRecordId({data: {rows: [{id: 'recB'}]}}),"
            " s.extractRecordId({data: {record: {id: 'recC'}}}),"
            " s.extractRecordId({id: 'recD'}),"
            " s.extractRecordId({data: null}), s.extractRecordId(null)];"
        )
        self.assertEqual(out, ["reczz28nMHffFZ3X", "recA", "recB", "recC", "recD", "", ""])

    def test_parse_tool_result(self):
        out = node_run(
            "const ok = s.parseToolResult({result: {content: [{type: 'text', text: '{\"data\":\"recOK\",\"traceId\":\"-\"}'}]}});"
            "const bad = s.parseToolResult({result: {isError: true, content: [{type: 'text', text: '调用失败\\n错误码：unauthorized'}]}});"
            "const to = s.parseToolResult({result: {isError: true, content: [{type: 'text', text: '错误码：timeout'}]}});"
            "const rpc = s.parseToolResult({error: {code: -32603}});"
            "return {ok: ok.ok, id: ok.recordId, bad: bad.ok, badCode: bad.error.code, toMsg: to.error.message, rpcCode: rpc.error.code};"
        )
        self.assertEqual(out["ok"], True)
        self.assertEqual(out["id"], "recOK")
        self.assertEqual(out["bad"], False)
        self.assertEqual(out["badCode"], "upstream_error")
        self.assertIn("超时", out["toMsg"])
        self.assertEqual(out["rpcCode"], "rpc_error")

    def test_no_token_literals_in_template(self):
        source = SERVER.read_text(encoding="utf-8")
        self.assertNotIn("Bearer ", source)
        self.assertIn("--local-env", source)
        self.assertNotIn(".env.local", source.split("凭据说明")[0] if "凭据说明" in source else "")
        # 模板不应直接读取凭据文件，只依赖连接器自行读取
        self.assertNotIn("readFileSync", source)


if __name__ == "__main__":
    unittest.main()
