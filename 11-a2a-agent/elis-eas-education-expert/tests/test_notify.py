import importlib.util
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
NOTIFY = ROOT / "skills" / "agent-im" / "scripts" / "notify.py"


def load_module():
    spec = importlib.util.spec_from_file_location("elis_notify", NOTIFY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class NotifyBindingTests(unittest.TestCase):
    def test_binding_payload_is_fixed(self):
        notify = load_module()
        binding = notify.load_binding()
        self.assertEqual(notify.payload_from(binding), {
            "agentCode": "PM",
            "platform": "FEISHU",
            "uuidType": "TIMUS",
            "uuid": "timus-2qZl443EiBm4kPBhOWb4",
            "message": "你好啊",
            "ext": {"groupMessage": False, "groupChatId": "", "mention": False},
        })

    def test_payload_message_can_be_overridden_with_order_info(self):
        notify = load_module()
        binding = notify.load_binding()
        text = "代跑买饭｜LUNCH-20261219-0001｜张三·一食堂·香辣鸡腿饭×1｜elis 已收单并开放抢单池"
        payload = notify.payload_from(binding, text)
        self.assertEqual(payload["message"], text)
        self.assertEqual(payload["agentCode"], "PM")
        self.assertEqual(payload["uuid"], "timus-2qZl443EiBm4kPBhOWb4")

    def test_payload_message_is_trimmed(self):
        notify = load_module()
        binding = notify.load_binding()
        self.assertEqual(notify.payload_from(binding, "  代跑买饭｜LUNCH-1  ")["message"], "代跑买饭｜LUNCH-1")

    def test_send_rejects_blank_message_before_request(self):
        notify = load_module()
        binding = notify.load_binding()
        with self.assertRaises(notify.ToolError):
            notify.send(binding, message="   ")

    def test_token_prefers_env_and_falls_back_to_private_file(self):
        notify = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            cred = Path(tmp) / "notify.env"
            cred.write_text("API_BASE_URL=https://example.invalid\n"
                            "TIMUS_ELIS_NOTIFY_TOKEN=file-token\n", encoding="utf-8")
            with mock.patch.object(notify, "TOKEN_FILE", cred), \
                 mock.patch.object(notify, "ENV_FILE", Path(tmp) / "missing.env"), \
                 mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(notify.load_config(),
                                 ("https://example.invalid", "file-token"))
            with mock.patch.object(notify, "TOKEN_FILE", cred), \
                 mock.patch.object(notify, "ENV_FILE", Path(tmp) / "missing.env"), \
                 mock.patch.dict(os.environ, {"API_BASE_URL": "https://env.invalid/",
                                              "TIMUS_ELIS_NOTIFY_TOKEN": "env-token"},
                                 clear=True):
                self.assertEqual(notify.load_config(),
                                 ("https://env.invalid", "env-token"))

    def test_no_token_material_inside_project(self):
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
