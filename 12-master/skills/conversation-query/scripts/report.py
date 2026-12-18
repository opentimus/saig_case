"""Read-only queries for the trusted local workspace, never registered in visitor plugin."""
from pathlib import Path
import sqlite3
import json
import sys
from contextlib import closing

DATABASE = Path(__file__).resolve().parents[3]/".private/conversations.sqlite3"


def report(db, kind="summary", session_id=None, days=None, topic=None, status=None,
           limit=50, offset=0, day=None):
    if not (1 <= limit <= 500 and offset >= 0):
        raise ValueError("invalid page")
    if kind == "sync":
        return db.execute("SELECT created_at,status FROM sync_logs ORDER BY rowid DESC LIMIT 1").fetchall()
    filters, args = [], []
    for value, expr in [(session_id, "m.session_id=?"), (status,"a.status=?"),
                        (topic,"instr(a.topics,?)>0"), (day,"date(m.created_at,'localtime')=?")]:
        if value is not None:
            filters.append(expr)
            args.append(value)
    if days is not None:
        if not 1 <= days <= 3650:
            raise ValueError("invalid days")
        filters.append("date(m.created_at,'localtime')>=date('now','localtime',?)")
        args.append(f"-{days-1} days")
    source = """ FROM messages m LEFT JOIN alerts a ON m.id=a.message_id
              LEFT JOIN receipts r ON r.message_id=m.id WHERE """
    if kind == "alerts":
        filters.append("a.message_id IS NOT NULL")
    source += " AND ".join(filters or ["1"])
    if kind == "summary":
        return db.execute("""SELECT count(distinct m.session_id) sessions,
          count(CASE WHEN sender='user' THEN 1 END) turns, count(a.message_id) alerts,
          count(CASE WHEN a.status='failed' THEN 1 END) failed,
          count(CASE WHEN instr(topics,'位置')>0 THEN 1 END) location,
          count(CASE WHEN instr(topics,'见面')>0 THEN 1 END) meeting,
          count(CASE WHEN instr(topics,'花钱')>0 THEN 1 END) spending""" + source, args).fetchall()
    if kind == "sessions":
        sql = """SELECT m.session_id,max(m.created_at) last_seen,sum(sender='user') turns,
                 count(a.message_id) alerts""" + source + " GROUP BY m.session_id ORDER BY last_seen DESC"
    elif kind in ("messages","alerts"):
        sql = """SELECT m.id,m.session_id,m.turn_id,m.created_at,m.sender,m.content,
                 a.topics,a.status,r.feishu_id,r.retries""" + source + " ORDER BY m.id DESC"
    else:
        raise ValueError("invalid report")
    rows = db.execute(sql+" LIMIT ? OFFSET ?", args+[limit, offset]).fetchall()
    return rows[::-1] if kind == "messages" else rows


if __name__ == "__main__":
    with closing(sqlite3.connect(DATABASE.as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        print(json.dumps([dict(r) for r in report(db, **json.load(sys.stdin))], ensure_ascii=False))
