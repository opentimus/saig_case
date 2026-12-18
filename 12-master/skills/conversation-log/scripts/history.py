"""Local, ordered visitor and assistant messages. JSON stdin only."""
import json
import os
import sqlite3
import sys
import uuid
from contextlib import closing
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILLS / "visitor-guard/scripts"))
from check import check, POLICY
from alerts import prepare, classify, FIXED
sys.path.insert(0, str(SKILLS / "timus-app-data/scripts"))
import student_cache
DATABASE = SKILLS.parent / ".private" / "conversations.sqlite3"


def connect(path=DATABASE):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    db = sqlite3.connect(path, timeout=10)
    db.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            turn_id TEXT NOT NULL,
            sender TEXT NOT NULL CHECK(sender IN ('user','assistant')),
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            UNIQUE(session_id,turn_id,sender)
        )""")
    db.execute("CREATE INDEX IF NOT EXISTS session_order ON messages(session_id,id)")
    db.execute("""CREATE TABLE IF NOT EXISTS alerts (
        message_id INTEGER PRIMARY KEY REFERENCES messages(id),
        topics TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending','sent','failed','unknown'))
    )""")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS sync_logs(ticket TEXT PRIMARY KEY, scope TEXT, keys TEXT,
            status TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS student_cache(field TEXT PRIMARY KEY,value TEXT,ticket TEXT);
        CREATE TABLE IF NOT EXISTS receipts(message_id INTEGER PRIMARY KEY,feishu_id TEXT,
            retries INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE VIEW IF NOT EXISTS sessions AS SELECT session_id, min(created_at) AS started,
            max(created_at) AS last_seen, sum(sender='user') AS turns FROM messages GROUP BY session_id;
    """)
    return db


def acknowledge(db, alert_id, status, feishu_id=None, retries=0):
    if status not in ("sent", "failed", "unknown"):
        raise ValueError("invalid status")
    with db:
        if not db.execute("UPDATE alerts SET status=? WHERE message_id=? AND status='pending'",
                          (status, alert_id)).rowcount:
            raise ValueError("unknown or completed alert")
        db.execute("INSERT INTO receipts(message_id,feishu_id,retries) VALUES(?,?,?)",
                   (alert_id, feishu_id, retries))
        db.execute("""INSERT OR IGNORE INTO messages(session_id,turn_id,sender,content)
                      SELECT session_id,turn_id,'assistant',? FROM messages WHERE id=?""",
                   (FIXED, alert_id))
    return {"recorded": True, "reply": FIXED}


def field_plan(keys, first=False, *, verify_only=False):
    from student_query import plan, PackError
    try:
        return plan(keys, first, verify_only=verify_only)
    except (PackError, OSError, KeyError, TypeError, ValueError):
        return {"error": "unavailable"}


def record(db, event):
    """Keep config I/O outside the SQLite write transaction."""
    keys = event.get("fields", [])
    if event["sender"] == "assistant" and classify(event):
        event = dict(event, content=FIXED, topics=classify(event), fields=[])
        event.pop("scope", None)
        keys = []
    if event["sender"] == "assistant" and (keys or "scope" in event):
        current = field_plan(keys, verify_only=True)
        if (not current.get("scope") or current["scope"] != event.get("scope")
                or current["denied"] or current["unknown"]):
            return {"retry": "recheck_fields", "allowed": (current["allowed"]
                    if current.get("scope") and current["scope"] == event.get("scope") else [])}
        if keys:
            values = student_cache.read(db, current)
            if not all(k in values for k in keys):
                return {"retry": "cache_unavailable", "allowed": list(values)}
    result = _store(db, event)
    if (event["sender"] == "user" and not result.get("duplicate")
            and not result.get("notification") and not result["reply"] and ("fields" in event or event.get("verify_binding"))):
        info = field_plan(keys, verify_only=True)
        if info.get("allowed"):
            info["values"] = student_cache.read(db, info)
        result["plan"] = info
    return result


def _store(db, event):
    sender = event["sender"]
    content = event["content"]
    session = event.get("session_id")
    turn = event.get("turn_id")
    if sender == "user":
        if session is None:
            session = uuid.uuid4().hex
        if turn is None:
            turn = uuid.uuid4().hex
    if (sender not in ("user", "assistant") or not isinstance(content, str)
            or not all(isinstance(x, str) and x.strip() for x in (session, turn))):
        raise ValueError("invalid message")
    result = dict(session_id=session, turn_id=turn)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if sender == "assistant" and not db.execute(
                "SELECT 1 FROM messages WHERE session_id=? AND turn_id=? AND sender='user'",
                (session, turn)).fetchone():
            raise ValueError("unknown turn")
        if sender == "assistant" and db.execute(
                "SELECT 1 FROM messages m JOIN alerts a ON m.id=a.message_id "
                "WHERE session_id=? AND turn_id=? AND status='pending'", (session,turn)).fetchone():
            raise ValueError("notification pending")
        inserted = db.execute("""INSERT INTO messages(session_id,turn_id,sender,content)
                      VALUES(?,?,?,?) ON CONFLICT(session_id,turn_id,sender) DO NOTHING""",
                   (session, turn, sender, content))
        row_id = inserted.lastrowid
        if not inserted.rowcount:
            row_id, stored = db.execute(
                "SELECT id,content FROM messages WHERE session_id=? AND turn_id=? AND sender=?",
                (session, turn, sender)).fetchone()
            if stored != content:
                raise ValueError("message conflict")
            if (sender == "assistant" or db.execute("SELECT 1 FROM alerts WHERE message_id=?",
                    (row_id,)).fetchone() or db.execute(
                    "SELECT 1 FROM messages WHERE session_id=? AND turn_id=? AND sender='assistant'",
                    (session, turn)).fetchone()):
                result["duplicate"] = True
                if sender == "user":
                    result["reply"] = None
                return result
        else:
            prepare(db, event, row_id, result)
        if sender == "user":
            if result.get("notification"):
                result["reply"] = None
                return result
            history = db.execute("""SELECT content, (julianday(created_at)-2440587.5)*86400 FROM messages WHERE session_id=?
                                  AND sender='user' AND id<=? ORDER BY id LIMIT ?""",
                                 (session, row_id, POLICY["max_turns"]+1)).fetchall()
            reply = check([row[0] for row in history], [row[1] for row in history])
            if reply:
                db.execute("""INSERT INTO messages(session_id,turn_id,sender,content)
                              VALUES(?,?,'assistant',?)
                              ON CONFLICT(session_id,turn_id,sender) DO NOTHING""",
                           (session, turn, reply))
            result["reply"] = reply or None
    return result


if __name__ == "__main__":
    try:
        with closing(connect()) as connection:
            if sys.argv[1:] == ["init"]:
                result = {"ready": True}
            elif sys.argv[1:] == ["sync-start"]:
                result = student_cache.begin(connection)
            elif sys.argv[1:] == ["sync-finish"]:
                result = student_cache.finish(connection, json.load(sys.stdin))
            elif sys.argv[1:] == ["receipt"]:
                result = acknowledge(connection, **json.load(sys.stdin))
            elif sys.argv[1:2] == ["ack"] and len(sys.argv) == 4:
                result = acknowledge(connection, int(sys.argv[2]), sys.argv[3])
            elif len(sys.argv) == 1:
                result = record(connection, json.load(sys.stdin))
            else:
                raise ValueError("invalid arguments")
            print(json.dumps(result, ensure_ascii=False))
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
        sys.exit("会话记录失败，请检查输入、会话标识或数据库状态")
