import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "timus-app-data"
sys.path.insert(0, str(DATA / "scripts"))
from pack_lib import load_pack, is_placeholder

CONFIG = ROOT / "permissions.json"


def binding():
    pack = load_pack(DATA / "references/timus-team.yaml")
    return pack["meta"].get("student_name", ""), pack["apps"]["EAS"]


def state(snapshot=None):
    student, app = snapshot or binding()
    fields = app["fields"]["student"]
    scope = [student, app["team_code"], app["tables"]["student"], fields]
    revision = hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    allowed = []
    if student and not is_placeholder(student) and CONFIG.exists():
        policy = json.loads(CONFIG.read_text())
        if policy["scope"] == revision:
            allowed = policy["allowed"]
            if type(allowed) != list or any(k not in fields for k in allowed):
                raise ValueError("Invalid policy")
    return dict(scope=revision, allowed=allowed,
                fields={k: v["platform"]["zh"] for k, v in fields.items()})


def save(body):
    current = state()
    keys = body["allowed"]
    if body["scope"] != current["scope"] or type(keys) != list or any(
            k not in current["fields"] for k in keys):
        raise ValueError("Invalid fields or schema changed")
    with tempfile.NamedTemporaryFile("w", dir=CONFIG.parent, delete=False) as f:
        json.dump(dict(scope=current["scope"], allowed=keys), f)
    os.replace(f.name, CONFIG)
    database = ROOT.parents[1] / ".private/conversations.sqlite3"
    if CONFIG.parent == ROOT and database.exists() and keys != current["allowed"]:
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(database)) as db, db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='student_cache'").fetchone():
                db.execute("DELETE FROM student_cache")
                db.execute("UPDATE sync_logs SET status='superseded' WHERE status='pending'")
    return state()


def serve():
    import secrets
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def handle_request(self):
            origin = "http://127.0.0.1:" + str(self.server.server_port)
            if self.headers.get("Host") != origin[7:] or self.path != self.server.route:
                return self.send_error(404)
            if self.command == "GET" and self.headers.get("Accept") != "application/json":
                payload = (ROOT / "assets/index.html").read_bytes()
                mime = "text/html"
            else:
                try:
                    if self.command == "POST":
                        n = int(self.headers["Content-Length"])
                        if (self.headers.get("Origin") != origin or
                                self.headers.get("Content-Type") != "application/json" or not 0 < n <= 16384):
                            return self.send_error(403)
                        result = save(json.loads(self.rfile.read(n)))
                    else:
                        result = state()
                    payload = json.dumps(result).encode()
                    mime = "application/json"
                except Exception:
                    return self.send_error(400)
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = handle_request

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.route = "/" + secrets.token_urlsafe(24)
    print(f"http://127.0.0.1:{server.server_port}{server.route}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        serve()
    else:
        policy = state()
        keys = sys.argv[2:]
        if sys.argv[1:2] != ["check"] or not keys or not set(keys) <= set(policy["allowed"]):
            sys.exit("禁止查询")
        print(json.dumps([policy["fields"][k] for k in keys], ensure_ascii=False))
