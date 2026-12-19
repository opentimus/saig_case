"""本地任务记录（每个 Agent 自己的 SQLite）：python3 -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "task-log" / "scripts"
AGENT = "frand-timus-expert"


def _call(home: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPTS / "task_log.py"), *args],
                          env=dict(os.environ, HOME=home), capture_output=True, text=True)


class TaskLogTests(unittest.TestCase):
    def test_history_is_isolated_in_own_db(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(_call(home, "add", "success", "代跑买饭下单：LUNCH-20261219-0001").returncode, 0)
            self.assertEqual(_call(home, "add", "failed", "收单校验失败：预算超限").returncode, 0)
            # 模拟脚本动作自动记 step（不依赖已移除的 data_tool）
            step = subprocess.run(
                [sys.executable, "-c",
                 "import sys; sys.path.insert(0, sys.argv[1]); "
                 "from task_log import run_step; "
                 "sys.exit(run_step('查看 Agent 绑定', lambda: None))",
                 str(SCRIPTS)],
                env=dict(os.environ, HOME=home), capture_output=True, text=True)
            self.assertEqual(step.returncode, 0, step.stderr)

            tasks = json.loads(_call(home, "list").stdout)
            self.assertEqual([t["status"] for t in tasks], ["failed", "success"])
            self.assertEqual([t["kind"] for t in tasks], ["task", "task"])
            steps = json.loads(_call(home, "list", "--steps").stdout)
            self.assertEqual([s["summary"] for s in steps], ["查看 Agent 绑定"])
            self.assertEqual(steps[0]["status"], "success")

            db = Path(home) / ".timus" / AGENT / "tasks.db"
            self.assertTrue(db.exists(), db)
            self.assertEqual(db.stat().st_mode & 0o777, 0o600)
            self.assertEqual(db.parent.stat().st_mode & 0o777, 0o700)
            # 只写自己的库：没有创建其他 Agent 的目录
            self.assertEqual([p.name for p in (Path(home) / ".timus").iterdir()], [AGENT])

    def test_rejects_bad_input_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(_call(home, "add", "unknown", "x").returncode, 2)
            self.assertEqual(_call(home, "add", "success", "   ").returncode, 2)
            self.assertEqual(_call(home, "add", "success", "长" * 201).returncode, 2)
            db = Path(home) / ".timus" / AGENT / "tasks.db"
            self.assertFalse(db.exists())


if __name__ == "__main__":
    unittest.main()
