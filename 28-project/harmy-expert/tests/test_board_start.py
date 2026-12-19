import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen, urljoin

SCRIPT = Path(__file__).resolve().parents[1] / "skills/defect-management/scripts/quick_start.py"


class BoardStartTests(unittest.TestCase):
    def test_local_preview(self):
        with tempfile.TemporaryDirectory() as root:
            args = [sys.executable, str(SCRIPT), "--no-cred", "--dir", root]
            info = json.loads(subprocess.check_output(args))
            self.assertNotIn("url", info)
            Path(root, "timus-cred.js").write_text("stale")
            with subprocess.Popen(args + ["--serve"], stdout=subprocess.PIPE) as proc:
                try:
                    url = json.loads(proc.stdout.readline())["url"]
                    with urlopen(url, timeout=3) as resp:
                        self.assertEqual(resp.read(), Path(info["html"]).read_bytes())
                    for path in ["/", "/timus-cred.js"]:
                        with self.assertRaises(HTTPError) as err:
                            urlopen(urljoin(url, path), timeout=3)
                        self.assertEqual(err.exception.code, 404)
                finally:
                    proc.terminate()
