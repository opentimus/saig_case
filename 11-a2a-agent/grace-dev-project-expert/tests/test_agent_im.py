"""agent-im 绑定与固定消息推送：python3 -m unittest tests.test_agent_im -v"""
from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "agent-im" / "scripts"
BINDINGS = ROOT / "skills" / "agent-im" / "references" / "agent-bindings.json"


class _Recorded(BaseHTTPRequestHandler):
    received: list = []

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        type(self).received.append({"auth": self.headers.get("Authorization"), "body": body})
        payload = json.dumps({"data": "om_test_message", "traceId": "-"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # 静音测试输出
        pass


class AgentImTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.bindings = self.dir / "bindings.json"
        self.server = HTTPServer(("127.0.0.1", 0), _Recorded)
        _Recorded.received = []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        endpoint = "http://127.0.0.1:{}/send".format(self.server.server_address[1])
        self.bindings.write_text(json.dumps({"agents": {"SALES": {
            "name": "SALES", "agent_code": "SALES", "endpoint": endpoint,
            "platform": "FEISHU", "uuid_type": "TIMUS",
            "uuid": "timus-test-user", "message": "固定消息",
            "ext": {"groupMessage": False, "groupChatId": "", "mention": True},
        }}}, ensure_ascii=False), encoding="utf-8")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def _run(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
        full_env = dict(os.environ, HOME=self.temp.name)
        for key in ("AGENT_IM_TOKEN", "CLIENT_TOKEN"):
            full_env.pop(key, None)
        full_env.update(env or {})
        return subprocess.run([sys.executable, str(SCRIPTS / "notify_agent.py"),
                               "--bindings", str(self.bindings), *args],
                              capture_output=True, text=True, env=full_env)

    def test_real_binding_is_registered(self) -> None:
        agents = json.loads(BINDINGS.read_text(encoding="utf-8"))["agents"]
        self.assertIn("SALES", agents)
        sales = agents["SALES"]
        self.assertEqual(sales["agent_code"], "SALES")
        self.assertEqual(sales["uuid"], "timus-2qZl443EiBm4kPBhOWb4")
        self.assertEqual(sales["uuid_type"], "TIMUS")
        self.assertEqual(sales["message"], "你好啊")
        self.assertEqual(sales["ext"], {"groupMessage": False, "groupChatId": "", "mention": True})
        self.assertNotIn("token", json.dumps(agents).lower())
        self.assertNotIn("Bearer", BINDINGS.read_text(encoding="utf-8"))

    def test_list_shows_bound_agents_without_token(self) -> None:
        proc = self._run("list")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = json.loads(proc.stdout)
        self.assertEqual(rows[0]["agent_code"], "SALES")
        self.assertNotIn("message", rows[0])

    def test_send_posts_fixed_message_once(self) -> None:
        proc = self._run("send", "SALES", "--timeout", "5", env={"AGENT_IM_TOKEN": "tok-test"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["messageId"], "om_test_message")
        self.assertEqual(len(_Recorded.received), 1)
        got = _Recorded.received[0]
        self.assertEqual(got["auth"], "Bearer tok-test")
        self.assertEqual(got["body"], {
            "agentCode": "SALES", "platform": "FEISHU", "uuidType": "TIMUS",
            "uuid": "timus-test-user", "message": "固定消息",
            "ext": {"groupMessage": False, "groupChatId": "", "mention": True},
        })

    def test_dry_run_sends_nothing_and_needs_no_token(self) -> None:
        proc = self._run("send", "SALES", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(_Recorded.received, [])
        self.assertEqual(json.loads(proc.stdout)["payload"]["message"], "固定消息")

    def test_message_keeps_legacy_default_when_not_provided(self) -> None:
        proc = self._run("send", "SALES", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["payload"]["message"], "固定消息")

    def test_message_override_is_sent_as_order_info(self) -> None:
        text = "代跑买饭｜LUNCH-20261219-0001｜张三·一食堂·香辣鸡腿饭×1｜grace 已抢单并取餐"
        proc = self._run("send", "SALES", "--timeout", "5", "--message", text,
                         env={"AGENT_IM_TOKEN": "tok-test"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["messageId"], "om_test_message")
        self.assertEqual(len(_Recorded.received), 1)
        self.assertEqual(_Recorded.received[0]["body"]["message"], text)
        self.assertEqual(_Recorded.received[0]["body"]["agentCode"], "SALES")

    def test_empty_message_is_rejected_before_sending(self) -> None:
        proc = self._run("send", "SALES", "--message", "   ", env={"AGENT_IM_TOKEN": "tok-test"})
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--message 不能为空", proc.stderr)
        self.assertEqual(_Recorded.received, [])

    def test_unbound_agent_is_rejected(self) -> None:
        proc = self._run("send", "PMO", "--dry-run")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("未绑定", proc.stderr)

    def test_missing_token_is_rejected(self) -> None:
        proc = self._run("send", "SALES")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("AGENT_IM_TOKEN", proc.stderr)
        self.assertEqual(_Recorded.received, [])

    def test_token_file_fallback(self) -> None:
        cred = self.dir / ".timus" / "grace-timus-expert" / "notify.env"
        cred.parent.mkdir(parents=True)
        cred.write_text("AGENT_IM_TOKEN=file-secret\n", encoding="utf-8")
        proc = self._run("send", "SALES", "--timeout", "5")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(_Recorded.received[0]["auth"], "Bearer file-secret")

    def test_token_absent_from_output(self) -> None:
        proc = self._run("send", "SALES", "--timeout", "5", env={"AGENT_IM_TOKEN": "tok-secret"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("tok-secret", proc.stdout + proc.stderr)

    def test_no_token_material_inside_project(self) -> None:
        import re
        pattern = re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-]{40,}")
        for path in ROOT.rglob("*"):
            if not path.is_file() or path.suffix in (".png", ".db", ".DS_Store"):
                continue
            if any(part in ("__pycache__", ".git", "tests") for part in path.parts):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            self.assertIsNone(pattern.search(text), str(path))


if __name__ == "__main__":
    unittest.main()
