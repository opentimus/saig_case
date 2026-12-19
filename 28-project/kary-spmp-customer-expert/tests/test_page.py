import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/timus-app-data/scripts"))
import open_page


class PageTests(unittest.TestCase):
    def test_title_is_text(self):
        title = "</title><script>__DATA_JSON__</script>"
        page = open_page.render(open_page.payload(title))
        self.assertIn("&lt;/title&gt;&lt;script&gt;__DATA_JSON__", page)
        self.assertNotIn(title, page)

    def test_failed_replace_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "timus-cred.js"
            open_page.write_atomic(path, "old")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with patch("os.replace", side_effect=OSError), self.assertRaises(OSError):
                open_page.write_atomic(path, "new")
            self.assertEqual(path.read_text(), "old")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_wrong_relay_target_rejected(self):
        with patch("http.client.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"ok":true,"port":47831,"target":"one","uptime":1}'
            self.assertTrue(open_page.relay_ready(47831, "one"))
            with self.assertRaises(open_page.BuildError):
                open_page.relay_ready(47831, "two")

    def test_only_queries_retry(self):
        with patch("build_cred.read_connector", return_value={"base":"https://example.org"}):
            relay = importlib.import_module("csp_relay")
        for action, attempts in [("add", 1), ("edit", 1), ("delete", 1), ("page", 2)]:
            with self.subTest(action=action), patch.object(relay, "_connection") as connect:
                connect.return_value.request.side_effect = ConnectionResetError
                with self.assertRaises(ConnectionResetError):
                    relay.upstream_post("/api/lowcode/normal/dify/app/table/record/" + action + "?a=1", b"", {})
                self.assertEqual(connect.call_count, attempts)
