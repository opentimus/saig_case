#!/usr/bin/env python3
"""本 Agent 的本地任务记录（SQLite）。纯标准库。

数据库：~/.timus/frand-timus-expert/tasks.db（目录 700、文件 600），首次运行自动创建，只属于本 Agent。
记录时间 UTC；kind=task 记录用户任务摘要与状态，kind=step 由脚本自动记录步骤。
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

AGENT = "frand-timus-expert"
STATUSES = ("success", "failed", "partial", "cancelled")
KINDS = ("task", "step")
MAX_SUMMARY = 200
SCHEMA = """CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    recorded_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    kind TEXT NOT NULL CHECK(kind IN ('task','step')),
    summary TEXT NOT NULL CHECK(length(trim(summary)) BETWEEN 1 AND 200),
    status TEXT NOT NULL CHECK(status IN ('success','failed','partial','cancelled'))
)"""


def db_path() -> Path:
    """本 Agent 自己的数据库文件；不同 Agent 互不共享。"""
    return Path.home() / ".timus" / AGENT / "tasks.db"


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = Path(path) if path else db_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    os.chmod(path, 0o600)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute(SCHEMA)
    db.commit()
    return db


def record(kind: str, summary: str, status: str) -> int:
    """写入一条记录，返回自增 id。"""
    if kind not in KINDS:
        raise ValueError("kind 只能是 task 或 step")
    if status not in STATUSES:
        raise ValueError("状态只能是 " + " / ".join(STATUSES))
    text = str(summary).strip()
    if not 1 <= len(text) <= MAX_SUMMARY:
        raise ValueError("摘要长度须为 1–200 字")
    with closing(connect()) as db, db:
        return db.execute("INSERT INTO tasks(kind,summary,status) VALUES (?,?,?)",
                          (kind, text, status)).lastrowid


def run_step(summary: str, action, *args):
    """执行脚本动作并自动记录一条 step；记账失败不影响业务结果。"""
    status = "failed"
    try:
        result = action(*args)
        if result in (None, 0):
            status = "success"
        return result
    finally:
        try:
            record("step", summary, status)
        except (sqlite3.Error, OSError, ValueError):
            print("未能保存本地步骤日志", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="本 Agent 的本地任务记录（SQLite）")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="记录一条任务摘要与状态")
    add.add_argument("status", choices=STATUSES)
    add.add_argument("summary")

    history = commands.add_parser("list", help="查看历史记录")
    history.add_argument("--steps", action="store_true", help="只看脚本步骤")
    history.add_argument("--limit", type=int, default=20)

    args = parser.parse_args(argv)
    if args.command == "add":
        if not 1 <= len(args.summary.strip()) <= MAX_SUMMARY:
            parser.error("摘要长度须为 1–200 字")
        print(json.dumps(record("task", args.summary, args.status), ensure_ascii=False))
        return 0
    if args.limit < 1:
        parser.error("条数必须为正数")
    with closing(connect()) as db:
        rows = [dict(row) for row in db.execute(
            "SELECT * FROM tasks WHERE kind=? ORDER BY id DESC LIMIT ?",
            ("step" if args.steps else "task", args.limit))]
    print(json.dumps(rows, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
