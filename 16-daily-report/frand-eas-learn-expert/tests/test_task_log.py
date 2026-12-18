import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class HistoryTest(unittest.TestCase):
    def test_history(self):
        scripts = Path(__file__).resolve().parents[1] / "skills/timus-app-data/scripts"
        with tempfile.TemporaryDirectory() as home:
            def call(script, *args):
                return subprocess.run([sys.executable, scripts / script, *args],
                                      env=dict(os.environ, HOME=home), capture_output=True,
                                      text=True, check=True).stdout

            call("task_log.py", "add", "success", "查询课程")
            call("task_log.py", "add", "failed", "生成报告失败")
            call("data_tool.py", "list")
            tasks = json.loads(call("task_log.py", "list"))
            self.assertEqual([t["status"] for t in tasks], ["failed", "success"])
            steps = json.loads(call("task_log.py", "list", "--steps"))
            self.assertEqual([s["summary"] for s in steps], ["本地数据 list"])
