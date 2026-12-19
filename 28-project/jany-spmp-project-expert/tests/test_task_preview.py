import json
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/manage-task-progress/scripts"))
import quick_start
from prepare_progress import DEFAULT_APP, prepare


def record(pid):
    return {"payloadFieldList": [{"name": "S.项目ID", "value": [{"text": pid}]}]}


class PreviewTests(unittest.TestCase):
    @patch("timus_api.fetch_all")
    def test_lazy_selection(self, fetch):
        fetch.return_value = [record("B"), record("A")]
        _, data, _, warnings = prepare(DEFAULT_APP, "missing", prefetch=False)
        fetch.assert_called_once()
        self.assertEqual(data["selected_project"], "B")
        self.assertNotIn("prefill", data)
        self.assertTrue(warnings)

    @patch("timus_api.fetch_all")
    def test_prefetch_and_memory_preview(self, fetch):
        fetch.side_effect = lambda app, table, *_: (
            [record("B"), record("A")] if table == "签约项目" else [record("A"), record("A"), record("B")])
        config = {"base": "https://example.invalid", "token": "preview-test-value"}
        args = Namespace(app=DEFAULT_APP, project="", no_prefetch=False, relay_port=1234)
        server = Namespace(server_port=args.relay_port)
        with patch.object(quick_start, "read_connector", return_value=config), redirect_stdout(StringIO()) as output:
            quick_start.generate(args, server)
        result = json.loads(output.getvalue())
        self.assertEqual(result["selected_project"], "A")
        self.assertEqual(result["prefilled"], 2)
        self.assertNotIn(config["token"].encode(), server.pages["/"][1])
        self.assertIn(config["token"].encode(), server.pages["/timus-cred.js"][1])
        _, data, _, _ = prepare(DEFAULT_APP, "B", prefetch=True)
        self.assertEqual(data["prefill"], {"project": "B", "rows": [record("B")]})

    def test_failed_child_stops_waiting(self):
        with patch.object(quick_start, "relay_ok", return_value=False), \
                patch("subprocess.Popen") as child, patch("time.sleep") as sleep:
            child.return_value.poll.return_value = 1
            self.assertEqual(quick_start.ensure_relay(47832), "failed")
            sleep.assert_not_called()

    def test_page_and_ping_share_dynamic_port(self):
        with patch("timus_config.read_connector", return_value={"base": "https://example.invalid"}), \
                patch.dict(sys.modules), quick_start.preview_server() as server:
            server.pages = {"/": ("text/html", b"tasks")}
            thread = threading.Thread(target=server.serve_forever, args=(0.02,))
            thread.start()
            conn = HTTPConnection(*server.server_address, timeout=2)
            try:
                conn.request("GET", "/")
                response = conn.getresponse()
                self.assertEqual(response.read(), b"tasks")
                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                conn.request("GET", "/ping")
                data = json.loads(conn.getresponse().read())
                self.assertTrue(data["ok"])
                self.assertEqual(data["port"], server.server_port)
            finally:
                conn.close()
                server.shutdown()
                thread.join()
