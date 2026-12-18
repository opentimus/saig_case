import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from urllib.request import urlopen

SCRIPT = Path(__file__).resolve().parents[1] / "skills/course-management/scripts/launch.py"


class LaunchTests(unittest.TestCase):
    def test_reuse_repair_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, TMPDIR=tmp, API_BASE_URL="https://example.invalid",
                       CLIENT_TOKEN="test-only")
            def run(page="course"):
                return json.loads(subprocess.check_output(
                    [sys.executable, str(SCRIPT), "--page", page], env=env))

            first = run()
            state = next(Path(tmp).glob("eas-*/*.json"))
            root = state.with_suffix("")
            def stop():
                pid = json.loads(state.read_text())["pid"]
                os.kill(pid, signal.SIGTERM)
            try:
                self.assertEqual(len(first["rebuilt"]), 6)
                for file in root.glob("*.html"):
                    html = file.read_text()
                    self.assertNotIn("__API_JS__", html)
                    self.assertIn("async function apiPost", html)
                    self.assertNotIn("test-only", html)
                if shutil.which("node"):
                    subprocess.run(["node", str(Path(__file__).with_name("pages.js")), str(root)], check=True)
                second = run("teacher")
                self.assertTrue(second["reused"])
                self.assertEqual(second["rebuilt"], [])
                with urlopen(second["url"], timeout=2) as response:
                    self.assertIn("教师管理", response.read().decode())
                (root / "course.html").unlink()
                self.assertEqual(run()["rebuilt"], ["course"])
                self.assertEqual((root / "timus-cred.js").stat().st_mode & 0o777, 0o600)
            finally:
                stop()
            restarted = run()
            try:
                self.assertFalse(restarted["reused"])
                self.assertEqual(restarted["rebuilt"], [])
            finally:
                stop()
