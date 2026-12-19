#!/usr/bin/env python3
"""Timus A2A Profile 1.0 运行时（P1：本机 mailbox 文件信箱）。纯标准库。

每个 Agent 插件各带一份；只读写自己的 ~/.timus/<agentId>/a2a.db 和自己的 mailbox；
发消息时只往对方 mailbox/inbox 原子写一个信封文件，不碰对方的数据库。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

A2A_VERSION = "1.0"
EXT_METADATA = "urn:timus:a2a:metadata:v1"
EXT_ORDER = "urn:timus:a2a:order:v1"

# ---- 本 Agent 身份（生成时固化，与插件根目录 agent-card.json 一致）----
AGENT = 'frand-timus-expert'
DISPLAY_NAME = '弗兰德'
ROLE = 'buyer'
ROLE_NAME = '下单人代理'
AGENT_CODE = 'FRAND'
PLUGIN_DIR = 'frand-eas-learn-expert'
DESCRIPTION = '学习与生活助理（弗兰德），A2A 代跑买饭流程中的下单人代理：代表用户创建午餐订单（菜品、预算、截止时间），推送给食堂收单台，接收抢单、改单与履约状态，验收并完成结算。'
VERSION = "1.0.0"
SKILLS = json.loads(r"""[{"id":"order.create","name":"午餐下单","description":"把用户代跑买饭需求结构化为午餐订单，配置路由索引并推送给食堂收单台。","tags":["order","buyer","lunch"],"examples":["帮我下单：一食堂香辣鸡腿饭×1+冰豆浆×1，预算 28 元，12:20 前送到"]},{"id":"order.track","name":"订单跟踪","description":"接收抢单、取餐、配送与售罄改单事件，向用户汇总订单进度并验收结算。","tags":["order","track"]},{"id":"metadata.manage","name":"订单元数据","description":"维护自己的订单、索引与配置元数据，并允许收单台按协议回写状态，骑手只读订单。","tags":["metadata"]}]""")
INITIAL_RESOURCES = json.loads(r"""[["config","order.lunch.schema/v1",{"fields":[{"name":"orderId","type":"string","required":true,"desc":"午餐订单号，例如 LUNCH-20261219-0001"},{"name":"customer","type":"string","required":true,"desc":"下单用户姓名"},{"name":"canteen","type":"string","required":true,"desc":"食堂/档口，例如 一食堂"},{"name":"menu","type":"array","required":true,"desc":"菜品列表，每项 {name, quantity, price}"},{"name":"budget","type":"number","required":true,"desc":"总预算（元）"},{"name":"deadline","type":"string","required":true,"desc":"最晚送达时间 HH:mm"},{"name":"status","type":"string","required":true,"desc":"created/accepted/claimed/delivered/completed/cancelled/change-proposed"},{"name":"pickupCode","type":"string","required":false,"desc":"收单台生成的取餐号"},{"name":"eta","type":"string","required":false,"desc":"骑手预计送达时间"},{"name":"proof","type":"object","required":false,"desc":"小票与送达凭证摘要"}],"version":1}],["config","index.schema/v1",{"fields":[{"name":"targets","type":"array","required":true,"desc":"路由目标，每项 {agent, role, purpose, payloadRef}"},{"name":"payloadRef","type":"string","required":true,"desc":"订单数据所在的 collection（data.order）"}],"version":1}],["profile","identity",{"agentId":"frand-timus-expert","displayName":"弗兰德","role":"buyer","roleName":"下单人代理","desc":"代跑买饭下单人代理"}]]""")
COLLECTIONS = json.loads(r"""["profile","config","index","data.order"]""")
ACCESS = json.loads(r"""{"default":"deny","peers":{"elis-timus-expert":{"collections":{"data.order":["get","list","update"]},"ops":["get","list","update"]},"grace-timus-expert":{"collections":{"data.order":["get","list"]},"ops":["get","list"]}}}""")

SCRIPT = Path(__file__).resolve()
PLUGIN_ROOT = SCRIPT.parents[3]
WORKSPACE = PLUGIN_ROOT.parent
CARD_FILE = PLUGIN_ROOT / "agent-card.json"

STATES = ("submitted", "working", "input-required", "auth-required", "completed", "failed", "canceled", "rejected")
FINAL_STATES = ("completed", "failed", "canceled", "rejected")
RETRYABLE_CODES = ("rate_limited", "timeout", "internal")

SCHEMA = """
CREATE TABLE IF NOT EXISTS metadata (
    collection TEXT NOT NULL,
    key TEXT NOT NULL,
    value_json TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    etag TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    PRIMARY KEY (collection, key)
);
CREATE TABLE IF NOT EXISTS peers (
    agent_id TEXT PRIMARY KEY,
    card_json TEXT NOT NULL,
    config_json TEXT,
    channel_json TEXT,
    permissions_json TEXT,
    etag TEXT,
    fetched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    direction TEXT NOT NULL CHECK(direction IN ('in', 'out')),
    from_agent TEXT NOT NULL,
    to_agent TEXT NOT NULL,
    context_id TEXT,
    task_id TEXT,
    method TEXT NOT NULL,
    kind TEXT NOT NULL,
    envelope_json TEXT NOT NULL,
    state TEXT NOT NULL,
    created_at TEXT NOT NULL,
    processed_at TEXT,
    error_json TEXT,
    response_json TEXT
);
CREATE TABLE IF NOT EXISTS a2a_tasks (
    id TEXT PRIMARY KEY,
    context_id TEXT,
    peer TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('client', 'server')),
    state TEXT NOT NULL,
    status_json TEXT,
    artifacts_json TEXT,
    history_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    source_message_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_metadata_collection ON metadata(collection);
CREATE INDEX IF NOT EXISTS idx_messages_state ON messages(state);
CREATE INDEX IF NOT EXISTS idx_tasks_peer ON a2a_tasks(peer);
"""


class A2AError(Exception):
    """协议层可预期错误（映射为协议 error 对象）。"""

    def __init__(self, code: str, message: str, retryable: bool = False, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable or code in RETRYABLE_CODES
        self.details = details


# ------------------------------------------------------------------ 基础工具

def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _ulid() -> str:
    ms = int(time.time() * 1000) & ((1 << 48) - 1)
    value = (ms << 80) | int.from_bytes(os.urandom(10), "big")
    chars = []
    for _ in range(26):
        chars.append(_CROCKFORD[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def new_id(prefix: str) -> str:
    return "{}_{}".format(prefix, _ulid())


def jdumps(obj, **kw) -> str:
    kw.setdefault("ensure_ascii", False)
    return json.dumps(obj, **kw)


def _etag(value_json: str, version: int) -> str:
    digest = hashlib.sha256(("{}:{}".format(version, value_json)).encode("utf-8")).hexdigest()[:16]
    return 'W/"{}"'.format(digest)


# ------------------------------------------------------------------ 路径与数据库

def agent_dir(agent: str | None = None) -> Path:
    return Path.home() / ".timus" / (agent or AGENT)


def db_path() -> Path:
    return agent_dir() / "a2a.db"


def mailbox_dir(name: str, agent: str | None = None) -> Path:
    return agent_dir(agent) / "mailbox" / name


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    if not path.exists():
        os.close(os.open(str(path), os.O_CREAT | os.O_WRONLY, 0o600))
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    db = sqlite3.connect(str(path))
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    db.commit()
    return db


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(str(tmp), str(path))


def _archive(path: Path) -> None:
    dest = mailbox_dir("archive") / path.name
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.replace(str(path), str(dest))


def _deadletter(path: Path, reason: str) -> None:
    dest = mailbox_dir("deadletter") / path.name
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.replace(str(path), str(dest))
    sidecar = dest.with_suffix(".reason.json")
    _atomic_write(sidecar, jdumps({"file": path.name, "reason": reason, "at": utcnow()}, indent=2))


# ------------------------------------------------------------------ Agent Card 与注册表

def channel_descriptor() -> dict:
    return {
        "channelId": "mailbox",
        "mode": "file",
        "address": "mailbox://{}/inbox".format(AGENT),
        "path": "~/.timus/{}/mailbox/inbox".format(AGENT),
        "delivery": "at-least-once",
        "ack": "response",
        "offline": True,
    }


def build_card() -> dict:
    return {
        "name": AGENT,
        "description": DESCRIPTION,
        "version": VERSION,
        "provider": {"organization": "Timus", "name": DISPLAY_NAME},
        "supportedInterfaces": [{
            "url": "mailbox://{}/inbox".format(AGENT),
            "protocolBinding": "TIMUS_MAILBOX",
            "protocolVersion": A2A_VERSION,
        }],
        "capabilities": {"streaming": True, "pushNotifications": True, "stateTransitionHistory": True},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "skills": SKILLS,
        "securitySchemes": {
            "bearer": {
                "type": "http",
                "scheme": "bearer",
                "description": "P2 跨机 HTTP JSON-RPC 绑定使用；P1 本机 mailbox 依赖同用户 700/600 文件权限。",
            }
        },
        "x-timus": {
            "agentId": AGENT,
            "displayName": DISPLAY_NAME,
            "role": ROLE,
            "roleName": ROLE_NAME,
            "plugin": PLUGIN_DIR,
            "agentCode": AGENT_CODE,
            "channel": channel_descriptor(),
            "storage": {
                "protocolDb": "~/.timus/{}/a2a.db".format(AGENT),
                "taskLogDb": "~/.timus/{}/tasks.db".format(AGENT),
            },
            "collections": COLLECTIONS,
            "access": ACCESS,
            "extensions": [EXT_METADATA, EXT_ORDER],
        },
    }


def load_card() -> dict:
    if CARD_FILE.exists():
        try:
            return json.loads(CARD_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return build_card()


def registry_path() -> Path:
    override = os.environ.get("TIMUS_A2A_REGISTRY", "").strip()
    if override:
        return Path(override).expanduser()
    return WORKSPACE / "registry" / "agents.json"


def _registry_root() -> Path:
    return registry_path().resolve().parent.parent


def load_registry() -> list:
    path = registry_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return []
    except ValueError as err:
        raise A2AError("internal", "注册表不是合法 JSON：{}".format(err))
    agents = data.get("agents") if isinstance(data, dict) else data
    return agents or []


def discover(agent_id: str | None = None) -> list:
    found = []
    for entry in load_registry():
        if agent_id and entry.get("agentId") != agent_id:
            continue
        card = None
        rel = entry.get("card")
        if rel:
            try:
                card = json.loads((_registry_root() / rel).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                card = None
        found.append({
            "agentId": entry.get("agentId"),
            "plugin": entry.get("plugin"),
            "role": entry.get("role"),
            "roleName": entry.get("roleName"),
            "card": card,
        })
    if agent_id and not found:
        raise A2AError("not_found", "注册表中没有该 Agent：{}".format(agent_id))
    return found


# ------------------------------------------------------------------ 初始化

def ensure_ready() -> None:
    with closing(connect()) as db:
        for name in ("inbox", "outbox", "archive", "deadletter"):
            d = mailbox_dir(name)
            d.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                os.chmod(d, 0o700)
            except OSError:
                pass
        _seed(db)


def _seed(db: sqlite3.Connection) -> None:
    has_bootstrap = db.execute(
        "SELECT 1 FROM metadata WHERE collection='profile' AND key='bootstrap'").fetchone()
    if has_bootstrap:
        return
    now = utcnow()
    seeds = [("channel", "mailbox", channel_descriptor())] + [tuple(x) for x in INITIAL_RESOURCES]
    with db:
        for collection, key, value in seeds:
            exists = db.execute("SELECT 1 FROM metadata WHERE collection=? AND key=?",
                                (collection, key)).fetchone()
            if exists:
                continue
            value_json = jdumps(value, sort_keys=True, separators=(",", ":"))
            db.execute(
                "INSERT INTO metadata(collection,key,value_json,version,etag,created_at,updated_at,updated_by)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (collection, key, value_json, 1, _etag(value_json, 1), now, now, AGENT))
        boot = jdumps({"initializedAt": now, "a2a": A2A_VERSION, "role": ROLE}, sort_keys=True,
                      separators=(",", ":"))
        db.execute(
            "INSERT INTO metadata(collection,key,value_json,version,etag,created_at,updated_at,updated_by)"
            " VALUES (?,?,?,?,?,?,?,?)",
            ("profile", "bootstrap", boot, 1, _etag(boot, 1), now, now, AGENT))


# ------------------------------------------------------------------ 元数据

def _resource(row: sqlite3.Row) -> dict:
    return {
        "collection": row["collection"],
        "key": row["key"],
        "value": json.loads(row["value_json"]),
        "version": row["version"],
        "etag": row["etag"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
        "updatedBy": row["updated_by"],
    }


def _like_escape(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _meta_get(db: sqlite3.Connection, collection: str, key: str) -> dict:
    row = db.execute("SELECT * FROM metadata WHERE collection=? AND key=?", (collection, key)).fetchone()
    if not row:
        raise A2AError("not_found", "元数据不存在：{}/{}".format(collection, key))
    return _resource(row)


def _meta_list(db: sqlite3.Connection, collection=None, prefix=None, limit=50, cursor=None) -> dict:
    limit = max(1, min(int(limit or 50), 200))
    offset = int(cursor or 0)
    sql = "SELECT * FROM metadata"
    where = []
    args = []
    if collection:
        where.append("collection=?")
        args.append(collection)
    if prefix:
        where.append("key LIKE ? ESCAPE '\\'")
        args.append(_like_escape(prefix) + "%")
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY collection, key LIMIT ? OFFSET ?"
    rows = db.execute(sql, args + [limit + 1, offset]).fetchall()
    items = [_resource(r) for r in rows[:limit]]
    next_cursor = str(offset + limit) if len(rows) > limit else None
    return {"items": items, "nextCursor": next_cursor}


def _meta_create(db: sqlite3.Connection, collection: str, key: str, value, actor: str) -> dict:
    if db.execute("SELECT 1 FROM metadata WHERE collection=? AND key=?", (collection, key)).fetchone():
        raise A2AError("conflict", "资源已存在：{}/{}".format(collection, key))
    now = utcnow()
    value_json = jdumps(value, sort_keys=True, separators=(",", ":"))
    etag = _etag(value_json, 1)
    db.execute(
        "INSERT INTO metadata(collection,key,value_json,version,etag,created_at,updated_at,updated_by)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (collection, key, value_json, 1, etag, now, now, actor))
    return _meta_get(db, collection, key)


def _meta_update(db: sqlite3.Connection, collection: str, key: str, if_match=None, patch=None,
                 value=None, actor: str = "", require_if_match: bool = False) -> dict:
    row = db.execute("SELECT * FROM metadata WHERE collection=? AND key=?", (collection, key)).fetchone()
    if not row:
        raise A2AError("not_found", "元数据不存在：{}/{}".format(collection, key))
    if require_if_match and not if_match:
        raise A2AError("bad_request", "更新已有资源必须带 ifMatch（当前 etag：{}）".format(row["etag"]),
                       details={"currentEtag": row["etag"]})
    if if_match and if_match != row["etag"]:
        raise A2AError("etag_mismatch", "etag 不匹配，资源已被修改",
                       details={"currentEtag": row["etag"], "currentVersion": row["version"]})
    if (patch is None) == (value is None):
        raise A2AError("bad_request", "patch 与 value 必须二选一")
    current = json.loads(row["value_json"])
    if patch is not None:
        if not isinstance(patch, dict) or not isinstance(current, dict):
            raise A2AError("bad_request", "patch 只支持对象类型资源")
        merged = dict(current)
        merged.update(patch)
        new_value = merged
    else:
        new_value = value
    version = int(row["version"]) + 1
    value_json = jdumps(new_value, sort_keys=True, separators=(",", ":"))
    etag = _etag(value_json, version)
    db.execute(
        "UPDATE metadata SET value_json=?, version=?, etag=?, updated_at=?, updated_by=?"
        " WHERE collection=? AND key=?",
        (value_json, version, etag, utcnow(), actor, collection, key))
    return _meta_get(db, collection, key)


def _meta_delete(db: sqlite3.Connection, collection: str, key: str, if_match=None,
                 require_if_match: bool = False) -> dict:
    row = db.execute("SELECT * FROM metadata WHERE collection=? AND key=?", (collection, key)).fetchone()
    if not row:
        raise A2AError("not_found", "元数据不存在：{}/{}".format(collection, key))
    if require_if_match and not if_match:
        raise A2AError("bad_request", "删除已有资源必须带 ifMatch（当前 etag：{}）".format(row["etag"]),
                       details={"currentEtag": row["etag"]})
    if if_match and if_match != row["etag"]:
        raise A2AError("etag_mismatch", "etag 不匹配，资源已被修改",
                       details={"currentEtag": row["etag"], "currentVersion": row["version"]})
    db.execute("DELETE FROM metadata WHERE collection=? AND key=?", (collection, key))
    return {"deleted": True, "collection": collection, "key": key}


# ------------------------------------------------------------------ ACL

def _collection_match(pattern: str, collection: str) -> bool:
    if pattern == "*":
        return True
    if pattern.endswith(".*"):
        return collection == pattern[:-2] or collection.startswith(pattern[:-1])
    if pattern.endswith("*"):
        return collection.startswith(pattern[:-1])
    return pattern == collection


def _access_allowed(card: dict, actor: str, collection: str, op: str) -> bool:
    access = ((card.get("x-timus") or {}).get("access") or {})
    rule = (access.get("peers") or {}).get(actor)
    if not isinstance(rule, dict):
        return False
    cols = rule.get("collections")
    if isinstance(cols, list):
        matched = "*" in cols or collection in cols
        return matched and op in (rule.get("ops") or [])
    if isinstance(cols, dict):
        for pattern, ops in cols.items():
            if _collection_match(pattern, collection) and op in (ops or []):
                return True
    return False


# ------------------------------------------------------------------ 任务

def _task_dict(row: sqlite3.Row) -> dict:
    status = json.loads(row["status_json"] or "{}") or {"state": row["state"]}
    meta = {"peer": row["peer"], "role": row["role"]}
    if row["source_message_id"]:
        meta["sourceMessageId"] = row["source_message_id"]
    return {
        "id": row["id"],
        "contextId": row["context_id"],
        "status": status,
        "artifacts": json.loads(row["artifacts_json"] or "[]"),
        "history": json.loads(row["history_json"] or "[]"),
        "metadata": meta,
    }


def _upsert_task(task: dict, peer: str, role: str = "client", source_message_id=None) -> None:
    tid = task.get("id")
    if not tid:
        return
    status = task.get("status") or {"state": "submitted"}
    state = status.get("state") or "submitted"
    artifacts = task.get("artifacts") or []
    history = task.get("history") or []
    now = utcnow()
    with closing(connect()) as db, db:
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (tid,)).fetchone()
        if row:
            db.execute(
                "UPDATE a2a_tasks SET context_id=COALESCE(?, context_id), state=?, status_json=?,"
                " artifacts_json=?, history_json=?, updated_at=? WHERE id=?",
                (task.get("contextId"), state, jdumps(status, sort_keys=True),
                 jdumps(artifacts) if artifacts else row["artifacts_json"],
                 jdumps(history) if history else row["history_json"], now, tid))
        else:
            db.execute(
                "INSERT INTO a2a_tasks(id,context_id,peer,role,state,status_json,artifacts_json,"
                "history_json,created_at,updated_at,source_message_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (tid, task.get("contextId"), peer, role, state, jdumps(status, sort_keys=True),
                 jdumps(artifacts), jdumps(history), now, now, source_message_id))


# ------------------------------------------------------------------ 投递

def _record_out(env: dict, method: str | None = None) -> None:
    with closing(connect()) as db, db:
        db.execute(
            "INSERT OR REPLACE INTO messages(id,direction,from_agent,to_agent,context_id,task_id,"
            "method,kind,envelope_json,state,created_at,processed_at,error_json,response_json)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (env["id"], "out", env.get("from"), env.get("to"), env.get("contextId"), env.get("taskId"),
             method or env.get("method") or env.get("kind"), env.get("kind"), jdumps(env), "sent",
             utcnow(), None, None, None))


def _deliver(env: dict, method: str | None = None) -> None:
    to = env.get("to")
    if not to:
        raise A2AError("bad_request", "信封缺少 to")
    target_dir = agent_dir(to)
    if not (target_dir / "a2a.db").exists() and not (target_dir / "mailbox").exists():
        raise A2AError("not_found", "未知或未初始化的 Agent：{}".format(to))
    text = jdumps(env, indent=2)
    _atomic_write(mailbox_dir("outbox") / (env["id"] + ".json"), text)
    inbox = mailbox_dir("inbox", to)
    inbox.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = inbox / (env["id"] + ".json.tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(str(tmp), str(inbox / (env["id"] + ".json")))
    _record_out(env, method)


def _request(to: str, method: str, params: dict, context_id=None, task_id=None) -> dict:
    env = {
        "a2a": A2A_VERSION,
        "id": new_id("msg"),
        "kind": "request",
        "method": method,
        "from": AGENT,
        "to": to,
        "sentAt": utcnow(),
    }
    if context_id:
        env["contextId"] = context_id
    if task_id:
        env["taskId"] = task_id
    env["meta"] = {"traceId": new_id("trace"), "idempotencyKey": env["id"], "attempt": 1, "ttlSec": 86400}
    env["params"] = params or {}
    _deliver(env)
    return env


def _event(method: str, to: str, params: dict, context_id=None, task_id=None) -> dict:
    env = {
        "a2a": A2A_VERSION,
        "id": new_id("msg"),
        "kind": "event",
        "method": method,
        "from": AGENT,
        "to": to,
        "sentAt": utcnow(),
    }
    if context_id:
        env["contextId"] = context_id
    if task_id:
        env["taskId"] = task_id
    env["meta"] = {"traceId": new_id("trace")}
    env["params"] = params or {}
    _deliver(env)
    return env


# ------------------------------------------------------------------ 收件处理

def _error_obj(err: A2AError, trace_id=None) -> dict:
    obj = {"code": err.code, "message": err.message, "retryable": bool(err.retryable)}
    if err.details is not None:
        obj["details"] = err.details
    if trace_id:
        obj["traceId"] = trace_id
    return obj


def _response_envelope(env: dict, result=None, error=None) -> dict:
    out = {
        "a2a": A2A_VERSION,
        "id": new_id("msg"),
        "kind": "response",
        "replyTo": env["id"],
        "from": AGENT,
        "to": env["from"],
        "sentAt": utcnow(),
    }
    if env.get("contextId"):
        out["contextId"] = env["contextId"]
    if env.get("taskId"):
        out["taskId"] = env["taskId"]
    meta = env.get("meta") or {}
    out_meta = {"idempotencyKey": out["id"]}
    if meta.get("traceId"):
        out_meta["traceId"] = meta["traceId"]
    if meta.get("attempt") is not None:
        out_meta["attempt"] = meta["attempt"]
    out["meta"] = out_meta
    if error is not None:
        out["error"] = error
    else:
        out["result"] = result
    return out


def _insert_in_message(env: dict, state: str, method: str | None = None,
                       error_json=None) -> bool:
    with closing(connect()) as db, db:
        if db.execute("SELECT 1 FROM messages WHERE id=?", (env["id"],)).fetchone():
            return False
        db.execute(
            "INSERT INTO messages(id,direction,from_agent,to_agent,context_id,task_id,method,kind,"
            "envelope_json,state,created_at,processed_at,error_json,response_json)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (env["id"], "in", env.get("from"), env.get("to"), env.get("contextId"), env.get("taskId"),
             method or env.get("method") or env.get("kind"), env.get("kind"), jdumps(env), state,
             utcnow(), None, error_json, None))
    return True


def _serve_request(env: dict) -> dict:
    method = env.get("method") or ""
    params = env.get("params")
    trace = (env.get("meta") or {}).get("traceId")
    if not _insert_in_message(env, "processing"):
        return {"id": env.get("id"), "kind": "request", "status": "duplicate"}
    try:
        if env.get("a2a") != A2A_VERSION:
            raise A2AError("unsupported_version", "不支持的协议版本：{}".format(env.get("a2a")))
        if not isinstance(params, dict):
            raise A2AError("bad_request", "params 必须是对象")
        result = _dispatch(env, method, params)
    except A2AError as err:
        error = _error_obj(err, trace)
        _deliver(_response_envelope(env, error=error), method=method)
        with closing(connect()) as db, db:
            db.execute("UPDATE messages SET state='failed', processed_at=?, error_json=? WHERE id=?",
                       (utcnow(), jdumps(error), env["id"]))
        return {"id": env["id"], "from": env.get("from"), "kind": "request", "method": method,
                "status": "error", "code": err.code, "message": err.message}
    _deliver(_response_envelope(env, result=result), method=method)
    with closing(connect()) as db, db:
        db.execute("UPDATE messages SET state='processed', processed_at=? WHERE id=?",
                   (utcnow(), env["id"]))
    return {"id": env["id"], "from": env.get("from"), "kind": "request", "method": method,
            "status": "ok"}


def _absorb_response(env: dict) -> dict:
    reply_to = env.get("replyTo")
    now = utcnow()
    method = None
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM messages WHERE id=? AND direction='out' AND kind='request'",
                         (reply_to,)).fetchone()
        if row:
            method = row["method"]
    error = env.get("error")
    _insert_in_message(env, "processed", method=method or "response",
                       error_json=jdumps(error) if error else None)
    with closing(connect()) as db, db:
        db.execute(
            "UPDATE messages SET state=?, processed_at=?, response_json=?, error_json=? WHERE id=?",
            ("failed" if error else "acked", now, jdumps(env), jdumps(error) if error else None,
             reply_to))
    if reply_to:
        src = mailbox_dir("outbox") / (reply_to + ".json")
        if src.exists():
            _archive(src)
    if error:
        return {"id": env["id"], "replyTo": reply_to, "method": method, "status": "error",
                "code": error.get("code"), "message": error.get("message")}
    result = env.get("result") or {}
    if method == "agent.handshake":
        _save_peer(env.get("from"), result)
    elif method == "message.send" and isinstance(result.get("task"), dict):
        _upsert_task(result["task"], peer=env.get("from"), role="client")
    elif method == "task.get" and isinstance(result.get("task"), dict):
        _upsert_task(result["task"], peer=env.get("from"), role="client")
    return {"id": env["id"], "replyTo": reply_to, "method": method, "status": "ok"}


def _absorb_event(env: dict) -> dict:
    method = env.get("method")
    params = env.get("params") if isinstance(env.get("params"), dict) else {}
    _insert_in_message(env, "processed", method=method or "event")
    if method == "task.status":
        tid = params.get("taskId") or env.get("taskId")
        state = params.get("state") or "working"
        status = params.get("status") or {"state": state, "timestamp": env.get("sentAt")}
        artifacts = params.get("artifacts") or []
        now = utcnow()
        with closing(connect()) as db, db:
            row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (tid,)).fetchone()
            if row:
                history = json.loads(row["history_json"] or "[]")
                history.append({"eventId": env["id"], "state": state,
                                "timestamp": env.get("sentAt"), "final": bool(params.get("final"))})
                db.execute(
                    "UPDATE a2a_tasks SET state=?, status_json=?, artifacts_json=?, history_json=?,"
                    " updated_at=? WHERE id=?",
                    (state, jdumps(status), jdumps(artifacts) if artifacts else row["artifacts_json"],
                     jdumps(history), now, tid))
            else:
                db.execute(
                    "INSERT INTO a2a_tasks(id,context_id,peer,role,state,status_json,artifacts_json,"
                    "history_json,created_at,updated_at,source_message_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (tid, env.get("contextId"), env.get("from"), "client", state, jdumps(status),
                     jdumps(artifacts),
                     jdumps([{"eventId": env["id"], "state": state, "timestamp": env.get("sentAt")}]),
                     now, now, None))
        return {"id": env["id"], "method": method, "taskId": tid, "state": state,
                "final": bool(params.get("final"))}
    return {"id": env["id"], "method": method, "status": "ignored"}


def _handle_envelope(env) -> tuple:
    if not isinstance(env, dict):
        return "deadletter", {"reason": "envelope_not_object"}
    if env.get("a2a") != A2A_VERSION:
        return "deadletter", {"id": env.get("id"), "reason": "unsupported_version"}
    if env.get("to") != AGENT:
        return "deadletter", {"id": env.get("id"), "reason": "recipient_mismatch",
                              "to": env.get("to")}
    kind = env.get("kind")
    if kind == "request":
        return "ok", _serve_request(env)
    if kind == "response":
        return "ok", _absorb_response(env)
    if kind == "event":
        return "ok", _absorb_event(env)
    return "deadletter", {"id": env.get("id"), "reason": "unknown_kind", "kind": kind}


def drain_inbox() -> list:
    inbox = mailbox_dir("inbox")
    inbox.mkdir(mode=0o700, parents=True, exist_ok=True)
    handled = []
    for path in sorted(inbox.glob("*.json")):
        try:
            env = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            _deadletter(path, "unreadable: {}".format(err))
            handled.append({"file": path.name, "status": "deadletter", "reason": "unreadable"})
            continue
        status, summary = _handle_envelope(env)
        if status == "deadletter":
            _deadletter(path, (summary or {}).get("reason", "deadletter"))
        else:
            _archive(path)
        summary = dict(summary or {})
        summary["result"] = status
        handled.append(summary)
    return handled


# ------------------------------------------------------------------ 服务端方法实现

def _handshake_result(requester: str) -> dict:
    card = load_card()
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM metadata WHERE collection='config' ORDER BY key").fetchall()
        config = [_resource(r) for r in rows]
    access = ((card.get("x-timus") or {}).get("access") or {})
    granted = (access.get("peers") or {}).get(requester) or {}
    return {
        "card": card,
        "config": config,
        "channel": channel_descriptor(),
        "permissions": {"collections": granted.get("collections") or {}},
    }


def _save_peer(peer: str, result: dict) -> None:
    card = result.get("card")
    if not isinstance(card, dict) or not peer:
        return
    card_json = jdumps(card, sort_keys=True)
    etag = 'W/"{}"'.format(hashlib.sha256(card_json.encode("utf-8")).hexdigest()[:16])
    with closing(connect()) as db, db:
        db.execute(
            "INSERT OR REPLACE INTO peers(agent_id,card_json,config_json,channel_json,"
            "permissions_json,etag,fetched_at) VALUES (?,?,?,?,?,?,?)",
            (peer, card_json, jdumps(result.get("config") or []),
             jdumps(result.get("channel") or {}), jdumps(result.get("permissions") or {}),
             etag, utcnow()))


def _meta_op_remote(env: dict, op: str, params: dict) -> dict:
    actor = env.get("from") or ""
    card = load_card()
    collection = params.get("collection")
    key = params.get("key")
    if op == "list":
        if not collection:
            raise A2AError("bad_request", "metadata.list 需要 collection")
        if not _access_allowed(card, actor, collection, "list"):
            raise A2AError("forbidden", "{} 无权 list {}".format(actor, collection),
                           details={"collection": collection, "op": "list"})
        with closing(connect()) as db:
            return _meta_list(db, collection=collection, prefix=params.get("prefix"),
                              limit=params.get("limit") or 50, cursor=params.get("cursor"))
    if not (collection and key):
        raise A2AError("bad_request", "metadata.{} 需要 collection 与 key".format(op))
    if op == "get":
        if not _access_allowed(card, actor, collection, "get"):
            raise A2AError("forbidden", "{} 无权 get {}".format(actor, collection),
                           details={"collection": collection, "op": "get"})
        with closing(connect()) as db:
            return {"resource": _meta_get(db, collection, key)}
    if op == "create":
        if not _access_allowed(card, actor, collection, "create"):
            raise A2AError("forbidden", "{} 无权 create {}".format(actor, collection),
                           details={"collection": collection, "op": "create"})
        if "value" not in params:
            raise A2AError("bad_request", "metadata.create 需要 value")
        with closing(connect()) as db, db:
            return {"resource": _meta_create(db, collection, key, params.get("value"), actor)}
    if op == "update":
        if not _access_allowed(card, actor, collection, "update"):
            raise A2AError("forbidden", "{} 无权 update {}".format(actor, collection),
                           details={"collection": collection, "op": "update"})
        with closing(connect()) as db, db:
            resource = _meta_update(db, collection, key, if_match=params.get("ifMatch"),
                                    patch=params.get("patch"), value=params.get("value"),
                                    actor=actor, require_if_match=True)
        return {"resource": resource}
    if op == "delete":
        if not _access_allowed(card, actor, collection, "delete"):
            raise A2AError("forbidden", "{} 无权 delete {}".format(actor, collection),
                           details={"collection": collection, "op": "delete"})
        with closing(connect()) as db, db:
            return _meta_delete(db, collection, key, if_match=params.get("ifMatch"),
                                require_if_match=True)
    raise A2AError("method_not_found", "未知的元数据操作：metadata.{}".format(op))


def _accept_message(env: dict, params: dict) -> dict:
    msg = params.get("message")
    if not isinstance(msg, dict) or not isinstance(msg.get("parts"), list) or not msg["parts"]:
        raise A2AError("bad_request", "message.send 需要非空的 message.parts")
    mid = msg.get("messageId") or new_id("msg")
    ctx = msg.get("contextId") or env.get("contextId") or new_id("ctx")
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM a2a_tasks WHERE source_message_id=?", (mid,)).fetchone()
    if row:
        return {"task": _task_dict(row)}
    task_id = new_id("tsk")
    now = utcnow()
    message = dict(msg)
    message["messageId"] = mid
    message["contextId"] = ctx
    message.setdefault("role", "user")
    message["taskId"] = task_id
    status = {"state": "submitted", "timestamp": now}
    task = {"id": task_id, "contextId": ctx, "status": status, "artifacts": [], "history": [message]}
    history = [message]
    with closing(connect()) as db, db:
        db.execute(
            "INSERT INTO a2a_tasks(id,context_id,peer,role,state,status_json,artifacts_json,"
            "history_json,created_at,updated_at,source_message_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (task_id, ctx, env.get("from"), "server", "submitted", jdumps(status), "[]",
             jdumps(history), now, now, mid))
    return {"task": task}


def _task_row_for(peer: str, task_id: str) -> sqlite3.Row:
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=? AND peer=?", (task_id, peer)).fetchone()
    if not row:
        raise A2AError("not_found", "任务不存在：{}".format(task_id))
    return row


def _list_tasks_for(peer: str, params: dict) -> dict:
    page_size = max(1, min(int(params.get("pageSize") or 20), 100))
    offset = int(params.get("pageToken") or 0)
    where = ["peer=?"]
    args = [peer]
    if params.get("contextId"):
        where.append("context_id=?")
        args.append(params["contextId"])
    if params.get("state"):
        where.append("state=?")
        args.append(params["state"])
    sql = "SELECT * FROM a2a_tasks WHERE " + " AND ".join(where) + " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
    with closing(connect()) as db:
        rows = db.execute(sql, args + [page_size + 1, offset]).fetchall()
    tasks = [_task_dict(r) for r in rows[:page_size]]
    token = str(offset + page_size) if len(rows) > page_size else None
    return {"tasks": tasks, "nextPageToken": token}


def _cancel_task_for(peer: str, task_id: str) -> dict:
    row = _task_row_for(peer, task_id)
    if row["state"] in FINAL_STATES:
        return _task_dict(row)
    now = utcnow()
    status = {"state": "canceled", "timestamp": now}
    with closing(connect()) as db, db:
        db.execute("UPDATE a2a_tasks SET state='canceled', status_json=?, updated_at=? WHERE id=?",
                   (jdumps(status), now, task_id))
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (task_id,)).fetchone()
    return _task_dict(row)


def _dispatch(env: dict, method: str, params: dict) -> dict:
    if method == "agent.card":
        return {"card": load_card()}
    if method == "agent.handshake":
        return _handshake_result(env.get("from") or "")
    if method.startswith("metadata."):
        return _meta_op_remote(env, method.split(".", 1)[1], params)
    if method == "message.send":
        return _accept_message(env, params)
    if method == "task.get":
        if not params.get("id"):
            raise A2AError("bad_request", "task.get 需要 id")
        return {"task": _task_dict(_task_row_for(env.get("from") or "", params["id"]))}
    if method == "task.list":
        return _list_tasks_for(env.get("from") or "", params)
    if method == "task.cancel":
        if not params.get("id"):
            raise A2AError("bad_request", "task.cancel 需要 id")
        return {"task": _cancel_task_for(env.get("from") or "", params["id"])}
    raise A2AError("method_not_found", "未实现的方法：{}".format(method))


# ------------------------------------------------------------------ CLI

def _print(obj) -> None:
    print(jdumps(obj, indent=2))


def cmd_init(_args) -> int:
    ensure_ready()
    with closing(connect()) as db:
        meta = db.execute("SELECT collection, COUNT(*) AS n FROM metadata GROUP BY collection ORDER BY collection").fetchall()
        counts = {r["collection"]: r["n"] for r in meta}
    _print({"agentId": AGENT, "role": ROLE, "db": str(db_path()), "mailbox": str(mailbox_dir("inbox")),
            "collections": counts})
    return 0


def cmd_card(args) -> int:
    if args.emit:
        _print(build_card())
        return 0
    if args.agent:
        entries = discover(args.agent)
        card = entries[0].get("card")
        if not card:
            raise A2AError("not_found", "注册表里有该 Agent，但读不到它的 agent-card.json")
        _print(card)
        return 0
    _print(load_card())
    return 0


def cmd_list(_args) -> int:
    agents = []
    for entry in discover():
        card = entry.get("card") or {}
        xt = card.get("x-timus") or {}
        agents.append({
            "agentId": entry.get("agentId"),
            "displayName": xt.get("displayName") or card.get("provider", {}).get("name"),
            "role": entry.get("role") or xt.get("role"),
            "roleName": entry.get("roleName") or xt.get("roleName"),
            "description": card.get("description"),
            "version": card.get("version"),
            "channel": xt.get("channel"),
            "plugin": entry.get("plugin"),
        })
    _print({"agents": agents})
    return 0


def cmd_handshake(args) -> int:
    discover(args.agent)
    env = _request(args.agent, "agent.handshake",
                   {"want": ["card", "config", "channel", "permissions"]})
    _print({"requestId": env["id"], "to": args.agent, "method": "agent.handshake", "status": "queued"})
    return 0


def cmd_send(args) -> int:
    parts = []
    if args.data:
        try:
            data = json.loads(args.data)
        except ValueError as err:
            raise A2AError("bad_request", "--data 不是合法 JSON：{}".format(err))
        parts.append({"data": data, "mediaType": "application/json"})
    if args.text:
        parts.append({"text": args.text})
    if not parts:
        raise A2AError("bad_request", "需要 --text 或 --data（可同时给）")
    message = {
        "messageId": new_id("msg"),
        "contextId": args.context or new_id("ctx"),
        "role": "user",
        "parts": parts,
    }
    if args.metadata:
        try:
            message["metadata"] = json.loads(args.metadata)
        except ValueError as err:
            raise A2AError("bad_request", "--metadata 不是合法 JSON：{}".format(err))
    params = {
        "message": message,
        "configuration": {
            "blocking": False,
            "acceptedOutputModes": ["application/json", "text/plain"],
            "historyLength": 20,
            "callback": {"channelId": "mailbox"},
        },
    }
    env = _request(args.agent, "message.send", params, context_id=args.context or message["contextId"],
                   task_id=args.task)
    _print({"requestId": env["id"], "messageId": message["messageId"], "contextId": message["contextId"],
            "to": args.agent, "method": "message.send", "status": "queued"})
    return 0


def cmd_call(args) -> int:
    discover(args.agent)
    try:
        params = json.loads(args.params) if args.params else {}
    except ValueError as err:
        raise A2AError("bad_request", "--params 不是合法 JSON：{}".format(err))
    if not isinstance(params, dict):
        raise A2AError("bad_request", "--params 必须是 JSON 对象")
    env = _request(args.agent, args.method, params, context_id=args.context, task_id=args.task)
    _print({"requestId": env["id"], "to": args.agent, "method": args.method, "status": "queued"})
    return 0


def cmd_inbox(_args) -> int:
    handled = drain_inbox()
    _print({"agentId": AGENT, "count": len(handled), "handled": handled})
    return 0


def cmd_messages(args) -> int:
    sql = "SELECT * FROM messages"
    where = []
    argsv = []
    if args.direction:
        where.append("direction=?")
        argsv.append(args.direction)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    with closing(connect()) as db:
        rows = db.execute(sql, argsv + [args.limit]).fetchall()
    out = []
    for r in rows:
        item = {
            "id": r["id"], "direction": r["direction"], "kind": r["kind"], "method": r["method"],
            "from": r["from_agent"], "to": r["to_agent"], "state": r["state"],
            "contextId": r["context_id"], "taskId": r["task_id"],
            "createdAt": r["created_at"], "processedAt": r["processed_at"],
        }
        if r["error_json"]:
            item["error"] = json.loads(r["error_json"])
        if args.full and r["response_json"]:
            item["response"] = json.loads(r["response_json"])
        out.append(item)
    _print(out)
    return 0


def cmd_peers(args) -> int:
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM peers ORDER BY agent_id").fetchall()
    out = []
    for r in rows:
        item = {
            "agentId": r["agent_id"],
            "etag": r["etag"],
            "fetchedAt": r["fetched_at"],
            "channel": json.loads(r["channel_json"] or "{}"),
            "configKeys": [c.get("key") for c in json.loads(r["config_json"] or "[]")],
            "permissions": json.loads(r["permissions_json"] or "{}"),
        }
        if getattr(args, "full", False):
            item["card"] = json.loads(r["card_json"] or "{}")
        out.append(item)
    _print(out)
    return 0


def cmd_tasks(args) -> int:
    where = []
    argsv = []
    if args.state:
        where.append("state=?")
        argsv.append(args.state)
    if args.role:
        where.append("role=?")
        argsv.append(args.role)
    sql = "SELECT * FROM a2a_tasks"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY updated_at DESC, id DESC LIMIT ?"
    with closing(connect()) as db:
        rows = db.execute(sql, argsv + [args.limit]).fetchall()
    _print([_task_dict(r) for r in rows])
    return 0


def cmd_task_get(args) -> int:
    with closing(connect()) as db:
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (args.id,)).fetchone()
    if not row:
        raise A2AError("not_found", "任务不存在：{}".format(args.id))
    _print(_task_dict(row))
    return 0


def cmd_task_update(args) -> int:
    if args.state not in STATES:
        raise A2AError("bad_request", "state 只能是：" + " / ".join(STATES))
    with closing(connect()) as db, db:
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (args.id,)).fetchone()
        if not row:
            raise A2AError("not_found", "任务不存在：{}".format(args.id))
        status = {"state": args.state, "timestamp": utcnow()}
        if args.summary:
            status["message"] = {
                "messageId": new_id("msg"),
                "role": "agent",
                "parts": [{"text": args.summary}],
                "metadata": {"language": "zh-CN"},
            }
        artifacts = json.loads(row["artifacts_json"] or "[]")
        for spec in (args.artifact or []):
            if "=" not in spec:
                raise A2AError("bad_request", "--artifact 需要 NAME=JSON")
            name, raw = spec.split("=", 1)
            try:
                value = json.loads(raw)
            except ValueError as err:
                raise A2AError("bad_request", "--artifact {} 的 JSON 无法解析：{}".format(name, err))
            artifacts.append({
                "artifactId": new_id("art"),
                "name": name,
                "parts": [{"data": value, "mediaType": "application/json"}],
            })
        db.execute(
            "UPDATE a2a_tasks SET state=?, status_json=?, artifacts_json=?, updated_at=? WHERE id=?",
            (args.state, jdumps(status), jdumps(artifacts), utcnow(), args.id))
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (args.id,)).fetchone()
        task = _task_dict(row)
        peer = row["peer"]
        context_id = row["context_id"]
    if not args.no_notify:
        params = {
            "taskId": task["id"],
            "state": args.state,
            "final": args.state in FINAL_STATES,
            "status": status,
            "artifacts": artifacts,
        }
        _event("task.status", peer, params, context_id=context_id, task_id=task["id"])
    _print(task)
    return 0


def cmd_task_cancel(args) -> int:
    if args.agent:
        discover(args.agent)
        env = _request(args.agent, "task.cancel", {"id": args.id})
        _print({"requestId": env["id"], "to": args.agent, "method": "task.cancel", "status": "queued"})
        return 0
    with closing(connect()) as db, db:
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (args.id,)).fetchone()
        if not row:
            raise A2AError("not_found", "任务不存在：{}".format(args.id))
        if row["state"] in FINAL_STATES:
            _print(_task_dict(row))
            return 0
        status = {"state": "canceled", "timestamp": utcnow()}
        db.execute("UPDATE a2a_tasks SET state='canceled', status_json=?, updated_at=? WHERE id=?",
                   (jdumps(status), utcnow(), args.id))
        row = db.execute("SELECT * FROM a2a_tasks WHERE id=?", (args.id,)).fetchone()
        task = _task_dict(row)
        peer, context_id = row["peer"], row["context_id"]
    if not args.no_notify:
        _event("task.status", peer,
               {"taskId": task["id"], "state": "canceled", "final": True, "status": status, "artifacts": []},
               context_id=context_id, task_id=task["id"])
    _print(task)
    return 0


def _md_remote(agent: str, method: str, params: dict) -> int:
    discover(agent)
    env = _request(agent, method, params)
    _print({"requestId": env["id"], "to": agent, "method": method, "status": "queued"})
    return 0


def _parse_json_arg(raw, label: str):
    try:
        return json.loads(raw)
    except ValueError as err:
        raise A2AError("bad_request", "{} 不是合法 JSON：{}".format(label, err))


def cmd_md(args) -> int:
    op = args.md_command
    agent = getattr(args, "agent", None)
    if op == "list":
        if agent:
            params = {k: v for k, v in (("collection", args.collection), ("prefix", args.prefix),
                                        ("limit", args.limit), ("cursor", args.cursor)) if v is not None}
            return _md_remote(agent, "metadata.list", params)
        with closing(connect()) as db:
            _print(_meta_list(db, collection=args.collection, prefix=args.prefix,
                              limit=args.limit or 50, cursor=args.cursor))
        return 0
    if op == "get":
        if agent:
            return _md_remote(agent, "metadata.get", {"collection": args.collection, "key": args.key})
        with closing(connect()) as db:
            _print({"resource": _meta_get(db, args.collection, args.key)})
        return 0
    if op == "create":
        value = _parse_json_arg(args.value, "--value")
        if agent:
            return _md_remote(agent, "metadata.create",
                              {"collection": args.collection, "key": args.key, "value": value})
        with closing(connect()) as db, db:
            _print({"resource": _meta_create(db, args.collection, args.key, value, AGENT)})
        return 0
    if op == "update":
        if (args.patch is None) == (args.value is None):
            raise A2AError("bad_request", "md update 需要 --patch 或 --value 二选一")
        params = {"collection": args.collection, "key": args.key}
        if args.if_match:
            params["ifMatch"] = args.if_match
        if args.patch is not None:
            params["patch"] = _parse_json_arg(args.patch, "--patch")
        else:
            params["value"] = _parse_json_arg(args.value, "--value")
        if agent:
            return _md_remote(agent, "metadata.update", params)
        with closing(connect()) as db, db:
            _print({"resource": _meta_update(db, args.collection, args.key,
                                             if_match=args.if_match, patch=params.get("patch"),
                                             value=params.get("value"), actor=AGENT)})
        return 0
    if op == "delete":
        params = {"collection": args.collection, "key": args.key}
        if args.if_match:
            params["ifMatch"] = args.if_match
        if agent:
            return _md_remote(agent, "metadata.delete", params)
        with closing(connect()) as db, db:
            _print(_meta_delete(db, args.collection, args.key, if_match=args.if_match))
        return 0
    raise A2AError("bad_request", "未知的 md 子命令")


def cmd_status(_args) -> int:
    with closing(connect()) as db:
        m = {r["state"]: r["n"] for r in db.execute(
            "SELECT state, COUNT(*) AS n FROM messages GROUP BY state")}
        t = {r["state"]: r["n"] for r in db.execute(
            "SELECT state, COUNT(*) AS n FROM a2a_tasks GROUP BY state")}
        meta = db.execute("SELECT COUNT(*) AS n FROM metadata").fetchone()["n"]
        peers = db.execute("SELECT COUNT(*) AS n FROM peers").fetchone()["n"]
    files = {}
    for name in ("inbox", "outbox", "archive", "deadletter"):
        d = mailbox_dir(name)
        files[name] = len(list(d.glob("*.json"))) if d.exists() else 0
    _print({"agentId": AGENT, "role": ROLE, "db": str(db_path()), "messages": m, "tasks": t,
            "metadata": meta, "peers": peers, "mailbox": files})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Timus A2A Profile 1.0 运行时（{}）".format(AGENT))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="初始化本 Agent 的 a2a.db、mailbox 与初始元数据")
    card = sub.add_parser("card", help="查看本 Agent 或对端 Agent 的 Agent Card")
    card.add_argument("--agent", help="从注册表读取指定 Agent 的静态 Card")
    card.add_argument("--emit", action="store_true", help="按脚本常量重新生成 Card")
    sub.add_parser("list", help="从注册表发现 Agent")
    hs = sub.add_parser("handshake", help="向对端发起握手：取 Card、初始化配置、消息通道与权限")
    hs.add_argument("agent")
    send = sub.add_parser("send", help="发送 message.send（建单/续接任务）")
    send.add_argument("agent")
    send.add_argument("--text")
    send.add_argument("--data", help="结构化 JSON 数据，作为 data part")
    send.add_argument("--context")
    send.add_argument("--task")
    send.add_argument("--metadata", help="Message 元数据（JSON）")
    call = sub.add_parser("call", help="通用请求：a2a call <agent> <method> --params JSON")
    call.add_argument("agent")
    call.add_argument("method")
    call.add_argument("--params")
    call.add_argument("--context")
    call.add_argument("--task")
    sub.add_parser("inbox", help="处理自己的信箱：自动应答协议请求，吸收响应与事件")
    msgs = sub.add_parser("messages", help="查看收发消息记录")
    msgs.add_argument("--direction", choices=("in", "out"))
    msgs.add_argument("--limit", type=int, default=20)
    msgs.add_argument("--full", action="store_true", help="附带 response 原文")
    peers = sub.add_parser("peers", help="查看已握手的对端")
    peers.add_argument("--full", action="store_true", help="附带对端 Agent Card 原文")
    tasks = sub.add_parser("tasks", help="查看任务列表")
    tasks.add_argument("--state")
    tasks.add_argument("--role", choices=("client", "server"))
    tasks.add_argument("--limit", type=int, default=20)
    task = sub.add_parser("task", help="任务查询/更新/取消")
    tsub = task.add_subparsers(dest="task_command", required=True)
    tget = tsub.add_parser("get")
    tget.add_argument("id")
    tup = tsub.add_parser("update")
    tup.add_argument("id")
    tup.add_argument("--state", required=True)
    tup.add_argument("--summary")
    tup.add_argument("--artifact", action="append", help="NAME=JSON，可重复")
    tup.add_argument("--no-notify", action="store_true", help="不发 task.status 事件")
    tcan = tsub.add_parser("cancel")
    tcan.add_argument("id")
    tcan.add_argument("--agent", help="向该 Agent 发 task.cancel 请求")
    tcan.add_argument("--no-notify", action="store_true")

    md = sub.add_parser("md", help="元数据通用 CRUD（带 --agent 时走协议远程）")
    mdsub = md.add_subparsers(dest="md_command", required=True)
    mlist = mdsub.add_parser("list")
    mlist.add_argument("--collection")
    mlist.add_argument("--prefix")
    mlist.add_argument("--limit", type=int, default=50)
    mlist.add_argument("--cursor")
    mlist.add_argument("--agent")
    mget = mdsub.add_parser("get")
    mget.add_argument("collection")
    mget.add_argument("key")
    mget.add_argument("--agent")
    mcreate = mdsub.add_parser("create")
    mcreate.add_argument("collection")
    mcreate.add_argument("key")
    mcreate.add_argument("--value", required=True)
    mcreate.add_argument("--agent")
    mupdate = mdsub.add_parser("update")
    mupdate.add_argument("collection")
    mupdate.add_argument("key")
    mupdate.add_argument("--patch")
    mupdate.add_argument("--value")
    mupdate.add_argument("--if-match")
    mupdate.add_argument("--agent")
    mdelete = mdsub.add_parser("delete")
    mdelete.add_argument("collection")
    mdelete.add_argument("key")
    mdelete.add_argument("--if-match")
    mdelete.add_argument("--agent")
    sub.add_parser("status", help="本 Agent 的协议状态概览")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        ensure_ready()
        handlers = {
            "init": cmd_init, "card": cmd_card, "list": cmd_list, "handshake": cmd_handshake,
            "send": cmd_send, "call": cmd_call, "inbox": cmd_inbox, "messages": cmd_messages,
            "peers": cmd_peers, "tasks": cmd_tasks, "md": cmd_md, "status": cmd_status,
        }
        if args.command == "task":
            handlers = {"get": cmd_task_get, "update": cmd_task_update, "cancel": cmd_task_cancel}
            return handlers[args.task_command](args)
        return handlers[args.command](args)
    except A2AError as err:
        _print({"error": _error_obj(err)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
