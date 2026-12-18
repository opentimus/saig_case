"""A refresh invalidates the prior snapshot before the connector call."""
import json
import uuid
from student_query import permissions, plan


def snapshot():
    policy = permissions.state()
    info = plan(policy["allowed"], first=True)
    if policy["scope"] != info["scope"] or info["denied"]:
        raise ValueError("binding changed")
    return policy, info


def begin(db):
    ticket = uuid.uuid4().hex
    with db:
        db.execute("DELETE FROM student_cache")
        db.execute("UPDATE sync_logs SET status='superseded' WHERE status='pending'")
        try:
            policy, info = snapshot()
        except Exception:
            db.execute("INSERT INTO sync_logs(ticket,status) VALUES(?,'failed')", (ticket,))
            policy = None
        if policy is not None:
            db.execute("INSERT INTO sync_logs(ticket,scope,keys,status) VALUES(?,?,?,'pending')",
                   (ticket, policy["scope"], json.dumps(policy["allowed"])))
    if policy is None:
        raise ValueError("binding unavailable")
    return dict(ticket=ticket, request=info["request"])


def render(value):
    if isinstance(value, list):
        return ''.join(map(render, value))
    if isinstance(value, dict):
        return render(value.get('text', value.get('name')))
    return '' if value is None else str(value)


def finish(db, payload):
    ticket = payload["ticket"]
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            policy, info = snapshot()
            expected = (policy["scope"], json.dumps(policy["allowed"]))
            if db.execute("SELECT scope,keys FROM sync_logs WHERE ticket=? AND status='pending'",
                          (ticket,)).fetchone() != expected:
                raise ValueError("stale sync")
            data = payload["data"]
            if data["total"] != 1 or len(data["rows"]) != 1 or data.get("has_more") or data.get("hasMore"):
                raise ValueError("ambiguous")
            entries = data["rows"][0]["payloadFieldList"]
            cells = {x["name"]: render(x.get("value")) for x in entries}
            fields = policy["fields"]
            if len(cells) != len(entries) or cells[fields["student_name"]] != info["avatar_name"]:
                raise ValueError("wrong student")
            values = [(key, cells[fields[key]], ticket) for key in policy["allowed"]
                      if cells.get(fields[key])]
            db.execute("DELETE FROM student_cache")
            db.executemany("INSERT INTO student_cache VALUES(?,?,?)", values)
            db.execute("UPDATE sync_logs SET status='ready' WHERE ticket=?", (ticket,))
            return dict(ready=True, count=len(values))
    except Exception:
        with db:
            db.execute("UPDATE sync_logs SET status='failed' WHERE ticket=? AND status='pending'", (ticket,))
        raise


def read(db, info):
    if not info.get("scope"):
        return {}
    with db:
        policy = permissions.state()
        db.execute("DELETE FROM student_cache WHERE ticket NOT IN "
                   "(SELECT ticket FROM sync_logs WHERE scope=? AND keys=? AND status='ready')",
                   (policy["scope"], json.dumps(policy["allowed"])))
        if info["scope"] != policy["scope"]:
            return {}
        return {key: value for key, value in db.execute("SELECT field,value FROM student_cache")
                if key in info["allowed"] and key in policy["allowed"]}
