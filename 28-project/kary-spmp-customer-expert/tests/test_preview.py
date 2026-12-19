import http.client
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/timus-app-data/scripts"))
import preview


class PreviewTests(unittest.TestCase):
    def test_reuse_and_allowed_files(self):
        with tempfile.TemporaryDirectory() as tmp, preview.ThreadingHTTPServer(
                (preview.HOST, 0), preview.Preview) as server:
            port = server.server_port
            page = Path(tmp) / "customer-12345678.html"
            page.write_text("test")
            with patch.object(preview, "ROOT", Path(tmp)), patch.object(preview, "PORT", port):
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    self.assertEqual(preview.launch(page), f"http://127.0.0.1:{port}/{page.name}")
                    for path, status in [("/" + page.name, 200), ("/", 404), ("/other.js", 404)]:
                        conn = http.client.HTTPConnection(preview.HOST, port, timeout=2)
                        conn.request("GET", path)
                        with conn.getresponse() as response:
                            self.assertEqual(response.status, status)
                            response.read()
                        conn.close()
                finally:
                    server.shutdown()
