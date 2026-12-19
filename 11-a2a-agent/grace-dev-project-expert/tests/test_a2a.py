"""Timus A2A Profile 1.0（P1 mailbox）：python3 -m unittest discover -s tests -v

用临时 HOME + 临时注册表跑通：初始化隔离 → 发现握手 → 元数据 CRUD/etag → 代跑买饭订单链路
→ 反向读写/ACL → 终态事件中继 → 幂等。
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

        # 握手 elis：食堂收单台，拿到 grab.schema 与 data.grab 权限
        self.call(F, "handshake", E)
        self.drain(E)
        self.drain(F)
        peers = self.call(F, "peers")
        e = [p for p in peers if p["agentId"] == E][0]
        self.assertEqual(e["configKeys"], ["grab.schema/v1"])
        self.assertIn("data.grab", e["permissions"]["collections"])
        self.assertEqual(e["channel"]["channelId"], "mailbox")

        # 握手 grace：代跑骑手，拿到 run.schema 与 data.fulfillment 权限
        self.call(F, "handshake", G)
        self.drain(G)
        self.drain(F)
        peers = self.call(F, "peers")
        g = [p for p in peers if p["agentId"] == G][0]
        self.assertEqual(g["configKeys"], ["run.schema/v1"])
        self.assertIn("data.fulfillment", g["permissions"]["collections"])

    def test_metadata_crud_and_etag(self) -> None:
        self.init_all()
        created = self.call(F, "md", "create", "data.order", "LUNCH-T1",
                            "--value", json.dumps({"orderId": "LUNCH-T1", "status": "created",
                                                   "customer": "张三", "canteen": "一食堂",
                                                   "menu": [{"name": "香辣鸡腿饭", "quantity": 1, "price": 18}],
                                                   "budget": 28.0, "deadline": "12:20"},
                                                  ensure_ascii=False))["resource"]
        self.assertEqual(created["version"], 1)
        self.assertEqual(created["updatedBy"], F)
        self.assertTrue(created["etag"].startswith('W/"'))
        # create 重复 -> conflict（非 0 退出）
        env = dict(os.environ, HOME=self.home, TIMUS_A2A_REGISTRY=str(self.registry))
        dup = subprocess.run([sys.executable, str(SCRIPT_OF[F]), "md", "create", "data.order", "LUNCH-T1",
                              "--value", "{}"], env=env, capture_output=True, text=True)
        self.assertEqual(dup.returncode, 1)
        self.assertEqual(json.loads(dup.stdout)["error"]["code"], "conflict")
        got = self.call(F, "md", "get", "data.order", "LUNCH-T1")["resource"]
        self.assertEqual(got["etag"], created["etag"])
        listed = self.call(F, "md", "list", "--collection", "data.order")
        self.assertEqual([i["key"] for i in listed["items"]], ["LUNCH-T1"])
        self.assertIsNone(listed["nextCursor"])
        upd = self.call(F, "md", "update", "data.order", "LUNCH-T1",
                        "--if-match", created["etag"], "--patch", '{"status":"accepted"}')["resource"]
        self.assertEqual(upd["version"], 2)
        self.assertEqual(upd["value"]["status"], "accepted")
        self.assertEqual(upd["value"]["orderId"], "LUNCH-T1")
        self.assertNotEqual(upd["etag"], created["etag"])
        # 错 etag -> etag_mismatch
        bad = subprocess.run([sys.executable, str(SCRIPT_OF[F]), "md", "update", "data.order", "LUNCH-T1",
                              "--if-match", 'W/"bogus"', "--patch", "{}"], env=env,
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["error"]["code"], "etag_mismatch")
        deleted = self.call(F, "md", "delete", "data.order", "LUNCH-T1")
        self.assertTrue(deleted["deleted"])
        self.assertEqual(self.call(F, "md", "list", "--collection", "data.order")["items"], [])

    def test_lunch_order_flow_end_to_end(self) -> None:
        self.init_all()
        # frand 握手 elis / grace
        for peer in (E, G):
            self.call(F, "handshake", peer)
        for peer in (E, G):
            self.drain(peer)
        self.drain(F)
        # frand 配路由索引 + 建午餐订单
        self.call(F, "md", "create", "index", "order.lunch/v1", "--value", json.dumps({
            "targets": [{"agent": E, "role": "fulfiller", "purpose": "收单校验、开放抢单池"},
                        {"agent": G, "role": "registrar", "purpose": "抢单、取餐、配送"}],
            "payloadRef": "data.order"}, ensure_ascii=False))
        order = {"orderId": "LUNCH-20261219-0001", "customer": "张三", "canteen": "一食堂",
                 "menu": [{"name": "香辣鸡腿饭", "quantity": 1, "price": 18},
                          {"name": "冰豆浆", "quantity": 1, "price": 4}],
                 "budget": 28.0, "deadline": "12:20", "status": "created"}
        order_res = self.call(F, "md", "create", "data.order", "LUNCH-20261219-0001",
                              "--value", json.dumps(order, ensure_ascii=False))["resource"]
        # frand 推订单给 elis（食堂收单台）
        ctx = "ctx_LUNCH-20261219-0001"
        self.call(F, "send", E, "--context", ctx, "--text", "代跑买饭订单 LUNCH-20261219-0001：请收单校验",
                  "--data", json.dumps({k: order[k] for k in ("orderId", "customer", "canteen", "menu", "budget", "deadline")},
                                       ensure_ascii=False),
                  "--metadata", '{"targetRole":"fulfiller","payloadRef":"data.order/LUNCH-20261219-0001"}')
        # elis 收件建单；frand 收响应
        self.drain(E)
        e_tasks = self.call(E, "tasks")
        self.assertEqual(len(e_tasks), 1)
        self.assertEqual(e_tasks[0]["status"]["state"], "submitted")
        self.assertEqual(e_tasks[0]["contextId"], ctx)
        e_task = e_tasks[0]["id"]
        self.drain(F)
        f_tasks = self.call(F, "tasks")
        self.assertEqual(len(f_tasks), 1)
        self.assertEqual(f_tasks[0]["id"], e_task)
        self.assertEqual(f_tasks[0]["metadata"]["role"], "client")

        # elis 反向读 frand 的订单
        self.call(E, "md", "get", "data.order", "LUNCH-20261219-0001", "--agent", F)
        self.drain(F)
        self.drain(E)
        e_out = self.call(E, "messages", "--direction", "out", "--limit", "5", "--full")
        get_resp = [m for m in e_out if m["method"] == "metadata.get"][0]
        etag = get_resp["response"]["result"]["resource"]["etag"]
        self.assertEqual(etag, order_res["etag"])

        # elis 用错 etag -> etag_mismatch
        self.call(E, "md", "update", "data.order", "LUNCH-20261219-0001", "--agent", F,
                  "--if-match", 'W/"bogus"', "--patch", '{"status":"accepted"}')
        self.drain(F)
        self.drain(E)
        e_out = self.call(E, "messages", "--direction", "out", "--limit", "5")
        failed = [m for m in e_out if m["state"] == "failed"]
        self.assertEqual(failed[0]["error"]["code"], "etag_mismatch")

        # elis 用正确 etag 回写接单结果
        self.call(E, "md", "update", "data.order", "LUNCH-20261219-0001", "--agent", F,
                  "--if-match", etag,
                  "--patch", json.dumps({"status": "accepted", "acceptedBy": E,
                                         "pickupCode": "PICK-018"}, ensure_ascii=False))
        self.drain(F)
        self.drain(E)
        after = self.call(F, "md", "get", "data.order", "LUNCH-20261219-0001")["resource"]
        self.assertEqual(after["version"], 2)
        self.assertEqual(after["value"]["status"], "accepted")
        self.assertEqual(after["updatedBy"], E)

        # elis 建抢单池并推给 grace
        grab_id = "GRAB-20261219-0001"
        grab = {"grabId": grab_id, "orderId": "LUNCH-20261219-0001", "state": "open",
                "claimDeadline": "12:05", "deliveryFee": 5.0, "pickupCode": "PICK-018",
                "canteen": "一食堂", "customer": "张三"}
        self.call(E, "md", "create", "data.grab", grab_id, "--value", json.dumps(grab, ensure_ascii=False))
        self.call(E, "send", G, "--context", ctx, "--text", "代跑买饭抢单 GRAB-20261219-0001：一食堂，取餐号 PICK-018，配送费 5 元",
                  "--data", json.dumps({"grabId": grab_id, "orderId": "LUNCH-20261219-0001",
                                        "pickupCode": "PICK-018", "deliveryFee": 5.0}, ensure_ascii=False),
                  "--metadata", '{"targetRole":"registrar","payloadRef":"data.grab/GRAB-20261219-0001"}')
        self.drain(G)
        g_tasks = self.call(G, "tasks")
        self.assertEqual(len(g_tasks), 1)
        g_task = g_tasks[0]["id"]
        self.assertEqual(g_tasks[0]["contextId"], ctx)
        self.drain(E)  # 吸收 grace 收单响应 + 中继给 frand 前的响应

        # grace 反向读 elis 的抢单池并带 etag 抢占
        self.call(G, "md", "get", "data.grab", grab_id, "--agent", E)
        self.drain(E)
        self.drain(G)
        g_out = self.call(G, "messages", "--direction", "out", "--limit", "5", "--full")
        grab_get = [m for m in g_out if m["method"] == "metadata.get"][0]
        grab_etag = grab_get["response"]["result"]["resource"]["etag"]
        self.call(G, "md", "update", "data.grab", grab_id, "--agent", E, "--if-match", grab_etag,
                  "--patch", json.dumps({"state": "claimed", "claimedBy": G, "claimSeq": 1},
                                        ensure_ascii=False))
        self.drain(E)
        self.drain(G)
        pool = self.call(E, "md", "get", "data.grab", grab_id)["resource"]
        self.assertEqual(pool["value"]["state"], "claimed")
        self.assertEqual(pool["value"]["claimedBy"], G)
        self.assertEqual(pool["value"]["claimSeq"], 1)

        # grace 本地建履约记录
        run_id = "RUN-20261219-0001"
        self.call(G, "md", "create", "data.fulfillment", run_id, "--value", json.dumps({
            "fulfillmentId": run_id, "orderId": "LUNCH-20261219-0001", "runner": G,
            "state": "claimed", "pickupCode": "PICK-018", "eta": "12:10"}, ensure_ascii=False))

        # grace 对 frand 的 data.order：只能 list，不能 update（forbidden）
        self.call(G, "md", "list", "--collection", "data.order", "--agent", F)
        self.drain(F)
        self.drain(G)
        g_out = self.call(G, "messages", "--direction", "out", "--limit", "3", "--full")
        listed = [m for m in g_out if m["method"] == "metadata.list"][0]
        self.assertEqual([i["key"] for i in listed["response"]["result"]["items"]],
                         ["LUNCH-20261219-0001"])
        self.call(G, "md", "update", "data.order", "LUNCH-20261219-0001", "--agent", F,
                  "--patch", '{"status":"hacked"}')
        self.drain(F)
        self.drain(G)
        g_out = self.call(G, "messages", "--direction", "out", "--limit", "2")
        self.assertEqual(g_out[0]["error"]["code"], "forbidden")
        self.assertEqual(g_out[0]["error"]["details"]["op"], "update")

        # grace 完成任务（制品 proof），elis 中继回 frand
        self.call(G, "task", "update", g_task, "--state", "working", "--summary", "已到一食堂取餐，正在配送")
        self.call(G, "task", "update", g_task, "--state", "completed", "--summary", "已送达并上传凭证",
                  "--artifact", 'proof={"orderId":"LUNCH-20261219-0001","receiptNo":"RC-20261219-018",'
                                '"deliveredAt":"2026-12-19 12:08:40"}')
        # elis 吸收 grace 的 task.status，用自己收单任务中继给 frand（completed + delivery 制品）
        self.drain(E)
        self.call(E, "task", "update", e_task, "--state", "working", "--summary", "骑手已抢单并配送中")
        self.call(E, "task", "update", e_task, "--state", "completed", "--summary", "骑手已送达并上传凭证",
                  "--artifact", 'delivery={"orderId":"LUNCH-20261219-0001","runner":"grace-timus-expert",'
                                '"receiptNo":"RC-20261219-018"}')
        handled = self.drain(F)["handled"]
        self.assertTrue(any(h.get("method") == "task.status" for h in handled))
        f_tasks = {t["metadata"]["peer"]: t for t in self.call(F, "tasks")}
        self.assertEqual(f_tasks[E]["status"]["state"], "completed")
        self.assertEqual(f_tasks[E]["artifacts"][0]["name"], "delivery")

    def test_idempotent_dedup_and_deadletter(self) -> None:
        self.init_all()
        self.call(F, "send", E, "--text", "代跑买饭订单 LUNCH-20261219-0001，请收单")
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
