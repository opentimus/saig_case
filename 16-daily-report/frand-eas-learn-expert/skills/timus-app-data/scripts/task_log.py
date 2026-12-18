"""Private SQLite history for this plugin."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

AGENT = "frand-timus-expert"


def connect():
    folder = Path.home() / ".timus" / AGENT
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "tasks.db"
    path.touch(mode=0o600, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY,
        recorded_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        kind TEXT NOT NULL CHECK(kind IN ('task','step')),
        summary TEXT NOT NULL CHECK(length(trim(summary)) BETWEEN 1 AND 200),
        status TEXT NOT NULL CHECK(status IN ('success','failed','partial','cancelled'))
    )""")
    return db


def record(kind, summary, status):
    with closing(connect()) as db, db:
        return db.execute("INSERT INTO tasks(kind,summary,status) VALUES (?,?,?)",
                          (kind, summary, status)).lastrowid


def run_step(summary, action, *args):
    status = "failed"
    try:
        result = action(*args)
        if result in (None, 0):
            status = "success"
        return result
    finally:
        try:
            record("step", summary, status)
        except (sqlite3.Error, OSError):
            print("未能保存本地步骤日志", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True, dest="command")
    add = commands.add_parser("add")
    add.add_argument("status", choices=("success", "failed", "partial", "cancelled"))
    add.add_argument("summary")
    history = commands.add_parser("list")
    history.add_argument("--steps", action="store_true")
    history.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if args.command == "add":
        if not 1 <= len(args.summary.strip()) <= 200:
            parser.error("摘要长度须为 1–200 字")
        result = record("task", args.summary.strip(), args.status)
    else:
        if args.limit < 1:
            parser.error("条数必须为正数")
        with closing(connect()) as db:
            result = [dict(row) for row in db.execute(
                "SELECT * FROM tasks WHERE kind=? ORDER BY id DESC LIMIT ?",
                ("step" if args.steps else "task", args.limit))]
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
