"""Timus A2A Profile 1.0（P1 mailbox）：python3 -m unittest discover -s tests -v

用临时 HOME + 临时注册表跑通：初始化隔离 → 发现握手 → 元数据 CRUD/etag → 订单链路 → 反向增删改查/ACL → 终态事件 → 幂等。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WS = ROOT.parent

F = "frand-timus-expert"
E = "elis-timus-expert"
G = "grace-timus-expert"

PLUGIN_OF = {
    F: WS / "frand-eas-learn-expert",
    E: WS / "elis-eas-education-expert",
    G: WS / "grace-dev-project-expert",
}
SCRIPT_OF = {aid: p / "skills" / "a2a" / "scripts" / "a2a.py" for aid, p in PLUGIN_OF.items()}


class A2ABase(unittest.TestCase):
    def setUp(self) -> None:
        self.home = tempfile.mkdtemp(prefix="timus-a2a-home-")
        self.regdir = Path(tempfile.mkdtemp(prefix="timus-a2a-reg-"))
        self.registry = self.regdir / "agents.json"
        entries = []
        for aid in (F, E, G):
            card = PLUGIN_OF[aid] / "agent-card.json"
            entries.append({"agentId": aid, "plugin": PLUGIN_OF[aid].name,
                            "role": json.loads(card.read_text(encoding="utf-8"))["x-timus"]["role"],
                            "card": str(card), "channel": {"channelId": "mailbox", "mode": "file",
                                                           "address": "mailbox://%s/inbox" % aid}})
        self.registry.write_text(json.dumps({"a2a": "1.0", "agents": entries}), encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.home, ignore_errors=True)
        shutil.rmtree(self.regdir, ignore_errors=True)

    # ---------------------------------------------------------------- helpers
    def call(self, aid: str, *args: str):
        env = dict(os.environ, HOME=self.home, TIMUS_A2A_REGISTRY=str(self.registry))
        p = subprocess.run([sys.executable, str(SCRIPT_OF[aid]), *args], env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, "%s %s -> %s %s" % (aid, args, p.stdout, p.stderr))
        try:
            return json.loads(p.stdout)
        except ValueError:
            self.fail("非 JSON 输出：%r" % (p.stdout[:400],))

    def init_all(self):
        for aid in (F, E, G):
            self.call(aid, "init")

    def agent_dir(self, aid: str) -> Path:
        return Path(self.home) / ".timus" / aid

    def drain(self, aid: str):
        return self.call(aid, "inbox")

    # ---------------------------------------------------------------- tests
    def test_init_creates_own_db_and_mailbox_with_private_perms(self) -> None:
        self.call(E, "init")
        d = self.agent_dir(E)
        db = d / "a2a.db"
        self.assertTrue(db.exists())
        self.assertEqual(db.stat().st_mode & 0o777, 0o600)
        self.assertEqual(d.stat().st_mode & 0o777, 0o700)
        for name in ("inbox", "outbox", "archive", "deadletter"):
            self.assertTrue((d / "mailbox" / name).is_dir(), name)
        # 只建自己的目录，不触碰其他 Agent
        self.assertEqual([p.name for p in (Path(self.home) / ".timus").iterdir()], [E])
        # 既有 tasks.db 不受影响（未创建、未修改）
        self.assertFalse((d / "tasks.db").exists())

    def test_discovery_and_handshake(self) -> None:
        self.init_all()
        listed = self.call(F, "list")
        ids = {a["agentId"] for a in listed["agents"]}
        self.assertEqual(ids, {F, E, G})
        roles = {a["agentId"]: a["role"] for a in listed["agents"]}
        self.assertEqual(roles, {F: "buyer", E: "fulfiller", G: "registrar"})
        # 本地 card 与注册表 card 一致
        self.assertEqual(self.call(F, "card")["name"], F)
        self.assertEqual(self.call(F, "card", "--agent", E)["name"], E)

        self.call(F, "handshake", E)
        self.drain(E)
        self.drain(F)
        peers = self.call(F, "peers")
        peer_ids = [p["agentId"] for p in peers]
        self.assertIn(E, peer_ids)
        e = [p for p in peers if p["agentId"] == E][0]
        self.assertEqual(e["configKeys"], ["fulfill.schema/v1"])
        self.assertIn("data.fulfillment", e["permissions"]["collections"])
        self.assertEqual(e["channel"]["channelId"], "mailbox")

    def test_metadata_crud_and_etag(self) -> None:
        self.init_all()
        created = self.call(F, "md", "create", "data.order", "ORD-T1",
                            "--value", '{"orderId":"ORD-T1","status":"created"}')["resource"]
        self.assertEqual(created["version"], 1)
        self.assertEqual(created["updatedBy"], F)
        self.assertTrue(created["etag"].startswith('W/"'))
        # create 重复 -> conflict（非 0 退出）
        env = dict(os.environ, HOME=self.home, TIMUS_A2A_REGISTRY=str(self.registry))
        dup = subprocess.run([sys.executable, str(SCRIPT_OF[F]), "md", "create", "data.order", "ORD-T1",
                              "--value", "{}"], env=env, capture_output=True, text=True)
        self.assertEqual(dup.returncode, 1)
        self.assertEqual(json.loads(dup.stdout)["error"]["code"], "conflict")
        got = self.call(F, "md", "get", "data.order", "ORD-T1")["resource"]
        self.assertEqual(got["etag"], created["etag"])
        listed = self.call(F, "md", "list", "--collection", "data.order")
        self.assertEqual([i["key"] for i in listed["items"]], ["ORD-T1"])
        self.assertIsNone(listed["nextCursor"])
        upd = self.call(F, "md", "update", "data.order", "ORD-T1",
                        "--if-match", created["etag"], "--patch", '{"status":"confirmed"}')["resource"]
        self.assertEqual(upd["version"], 2)
        self.assertEqual(upd["value"]["status"], "confirmed")
        self.assertEqual(upd["value"]["orderId"], "ORD-T1")
        self.assertNotEqual(upd["etag"], created["etag"])
        # 错 etag -> etag_mismatch
        bad = subprocess.run([sys.executable, str(SCRIPT_OF[F]), "md", "update", "data.order", "ORD-T1",
                              "--if-match", 'W/"bogus"', "--patch", "{}"], env=env,
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["error"]["code"], "etag_mismatch")
        deleted = self.call(F, "md", "delete", "data.order", "ORD-T1")
        self.assertTrue(deleted["deleted"])
        self.assertEqual(self.call(F, "md", "list", "--collection", "data.order")["items"], [])

    def test_order_flow_end_to_end(self) -> None:
        self.init_all()
        # A 握手 B、C
        for peer in (E, G):
            self.call(F, "handshake", peer)
        for peer in (E, G):
            self.drain(peer)
        self.drain(F)
        # A 配索引 + 建订单
        self.call(F, "md", "create", "index", "order.elective/v1", "--value", json.dumps({
            "targets": [{"agent": E, "role": "fulfiller"}, {"agent": G, "role": "registrar"}],
            "payloadRef": "data.order"}, ensure_ascii=False))
        order = {"orderId": "ORD-20261218-0001", "student": "张三", "course": "宏观经济学",
                 "quantity": 1, "amount": 0, "status": "created"}
        order_res = self.call(F, "md", "create", "data.order", "ORD-20261218-0001",
                              "--value", json.dumps(order, ensure_ascii=False))["resource"]
        # A 推送 message.send 给 B、C
        ctx = "ctx_ORD-20261218-0001"
        payload = json.dumps({k: order[k] for k in ("orderId", "student", "course", "quantity")},
                             ensure_ascii=False)
        self.call(F, "send", E, "--context", ctx, "--text", "请校验名额", "--data", payload,
                  "--metadata", '{"targetRole":"fulfiller","payloadRef":"data.order/ORD-20261218-0001"}')
        self.call(F, "send", G, "--context", ctx, "--text", "请登记待办", "--data", payload,
                  "--metadata", '{"targetRole":"registrar","payloadRef":"data.order/ORD-20261218-0001"}')
        # B、C 收件建单
        self.drain(E)
        self.drain(G)
        b_tasks = self.call(E, "tasks")
        c_tasks = self.call(G, "tasks")
        self.assertEqual(len(b_tasks), 1)
        self.assertEqual(len(c_tasks), 1)
        b_task, c_task = b_tasks[0]["id"], c_tasks[0]["id"]
        self.assertEqual(b_tasks[0]["status"]["state"], "submitted")
        self.assertEqual(b_tasks[0]["contextId"], ctx)
        # A 收响应，拿到两个 client 侧任务
        self.drain(F)
        a_tasks = {t["metadata"]["peer"]: t for t in self.call(F, "tasks")}
        self.assertEqual(a_tasks[E]["id"], b_task)
        self.assertEqual(a_tasks[G]["id"], c_task)
        self.assertEqual(a_tasks[E]["metadata"]["role"], "client")

        # B 反向读 A 的订单
        self.call(E, "md", "get", "data.order", "ORD-20261218-0001", "--agent", F)
        self.drain(F)
        self.drain(E)
        b_out = self.call(E, "messages", "--direction", "out", "--limit", "5", "--full")
        get_resp = [m for m in b_out if m["method"] == "metadata.get"][0]
        etag = get_resp["response"]["result"]["resource"]["etag"]
        self.assertEqual(etag, order_res["etag"])

        # B 用错 etag -> etag_mismatch
        self.call(E, "md", "update", "data.order", "ORD-20261218-0001", "--agent", F,
                  "--if-match", 'W/"bogus"', "--patch", '{"status":"confirmed"}')
        self.drain(F)
        self.drain(E)
        b_out = self.call(E, "messages", "--direction", "out", "--limit", "5")
        failed = [m for m in b_out if m["state"] == "failed"]
        self.assertEqual(failed[0]["error"]["code"], "etag_mismatch")

        # B 用正确 etag 回写履约结果
        self.call(E, "md", "update", "data.order", "ORD-20261218-0001", "--agent", F,
                  "--if-match", etag,
                  "--patch", json.dumps({"status": "confirmed", "seatCheck": "ok",
                                         "allocations": [{"className": "经管1班", "teacher": "王老师"}]},
                                        ensure_ascii=False))
        self.drain(F)
        self.drain(E)
        after = self.call(F, "md", "get", "data.order", "ORD-20261218-0001")["resource"]
        self.assertEqual(after["version"], 2)
        self.assertEqual(after["value"]["status"], "confirmed")
        self.assertEqual(after["updatedBy"], E)

        # C 对 A 的订单：可 list、不可 update（forbidden）；可 create/update/delete 备注
        self.call(G, "md", "list", "--collection", "data.order", "--agent", F)
        self.drain(F)
        self.drain(G)
        c_out = self.call(G, "messages", "--direction", "out", "--limit", "3", "--full")
        listed = [m for m in c_out if m["method"] == "metadata.list"][0]
        self.assertEqual([i["key"] for i in listed["response"]["result"]["items"]],
                         ["ORD-20261218-0001"])

        self.call(G, "md", "update", "data.order", "ORD-20261218-0001", "--agent", F,
                  "--patch", '{"status":"hacked"}')
        self.drain(F)
        self.drain(G)
        c_out = self.call(G, "messages", "--direction", "out", "--limit", "2")
        self.assertEqual(c_out[0]["error"]["code"], "forbidden")
        self.assertEqual(c_out[0]["error"]["details"]["op"], "update")

        note = {"todoId": "TODO-7781", "title": "教材采购：宏观经济学", "priority": "P1"}
        self.call(G, "md", "create", "data.order_note", "ORD-20261218-0001-grace", "--agent", F,
                  "--value", json.dumps(note, ensure_ascii=False))
        self.drain(F)
        self.drain(G)
        notes = self.call(F, "md", "list", "--collection", "data.order_note")["items"]
        self.assertEqual([(n["key"], n["updatedBy"]) for n in notes],
                         [("ORD-20261218-0001-grace", G)])
        note_etag = notes[0]["etag"]
        self.call(G, "md", "update", "data.order_note", "ORD-20261218-0001-grace", "--agent", F,
                  "--if-match", note_etag, "--patch", '{"priority":"P0"}')
        self.drain(F)
        self.drain(G)
        self.assertEqual(self.call(F, "md", "get", "data.order_note", "ORD-20261218-0001-grace")
                         ["resource"]["value"]["priority"], "P0")
        note2 = self.call(F, "md", "get", "data.order_note", "ORD-20261218-0001-grace")["resource"]
        self.call(G, "md", "delete", "data.order_note", "ORD-20261218-0001-grace", "--agent", F,
                  "--if-match", note2["etag"])
        self.drain(F)
        self.drain(G)
        self.assertEqual(self.call(F, "md", "list", "--collection", "data.order_note")["items"], [])

        # B、C 推进任务：working -> completed（带制品），自动回发 task.status 事件
        self.call(E, "task", "update", b_task, "--state", "working", "--summary", "校验名额中")
        self.call(E, "task", "update", b_task, "--state", "completed", "--summary", "名额校验通过",
                  "--artifact", 'fulfillment={"seatCheck":"ok","status":"confirmed"}')
        self.call(G, "task", "update", c_task, "--state", "completed", "--summary", "已登记待办",
                  "--artifact", 'registration={"todoId":"TODO-7781"}')
        # A 收事件
        handled = self.drain(F)["handled"]
        self.assertEqual(sum(1 for h in handled if h.get("method") == "task.status"), 3)
        a_tasks = {t["metadata"]["peer"]: t for t in self.call(F, "tasks")}
        self.assertEqual(a_tasks[E]["status"]["state"], "completed")
        self.assertEqual(a_tasks[G]["status"]["state"], "completed")
        self.assertEqual(a_tasks[E]["artifacts"][0]["name"], "fulfillment")
        self.assertEqual(a_tasks[G]["artifacts"][0]["parts"][0]["data"]["todoId"], "TODO-7781")

    def test_idempotent_dedup_and_deadletter(self) -> None:
        self.init_all()
        self.call(F, "send", E, "--text", "hi")
        # 手工把同一封信封再放一次 inbox（模拟重复投递）
        inbox = self.agent_dir(E) / "mailbox" / "inbox"
        files = sorted(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        dup = inbox / ("dup-" + files[0].name)
        dup.write_text(files[0].read_text(encoding="utf-8"), encoding="utf-8")
        handled = self.drain(E)["handled"]
        statuses = sorted(h.get("status") for h in handled)
        self.assertEqual(statuses, ["duplicate", "ok"])
        # 只建了一个任务（同一个信封 id 被幂等跳过）
        self.assertEqual(len(self.call(E, "tasks")), 1)
        # 不可解析的信封进 deadletter
        (inbox / "broken.json").write_text("{not json", encoding="utf-8")
        self.drain(E)
        dl = list((self.agent_dir(E) / "mailbox" / "deadletter").glob("*.json"))
        self.assertTrue(any(p.name.startswith("broken") for p in dl))


if __name__ == "__main__":
    unittest.main()
