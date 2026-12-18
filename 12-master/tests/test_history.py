import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/conversation-log/scripts"))
from history import connect, record, acknowledge
from runtime import load, process


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"test.sqlite3"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)

    def test_roundtrip(self):
        text = "你好'\n第二行🙂"
        user = dict(sender="user", content=text, session_id="a", turn_id="1")
        record(self.db, user)
        reply = dict(user, sender="assistant", content="你好")
        record(self.db, reply)
        record(self.db, reply)
        self.assertTrue(record(self.db, user)["duplicate"])
        self.assertIsNone(record(self.db, user)["reply"])
        with self.assertRaises(ValueError):
            record(self.db, dict(user, content="覆盖"))
        other = connect(self.path)
        self.addCleanup(other.close)
        self.assertEqual(other.execute("SELECT sender,content FROM messages ORDER BY id").fetchall(),
                         [("user", text), ("assistant", "你好")])

    def test_block(self):
        def send(value, session="a"):
            return process(self.db, dict(sender="user", content=value, session_id=session), lambda **kw: {"messageId":"demo"})["reply"]
        self.assertEqual(send("约吗？"), "我需要问问我的主任。")
        send("1")
        self.assertEqual(send("1"), "你被识别为骚扰用户。")
        self.assertIsNone(send("1","b"))
        for i in range(9):
            self.db.execute("UPDATE messages SET created_at=datetime(created_at,'-15 seconds')")
            self.db.commit()
            self.assertIsNone(send(f"普通问题{i}","b"))
        self.assertIn("10轮", send("普通问题","b"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM messages WHERE sender='assistant'").fetchone()[0], 3)

    def test_alert_before_block_and_deduplication(self):
        from history import acknowledge
        event = dict(sender="user", session_id="a", turn_id="1", content="约吗？发定位，给我转账")
        result = record(self.db, event)
        self.assertIsNone(result["reply"])
        self.assertEqual(result["notification"]["topics"], ["花钱", "见面", "位置"])
        acknowledge(self.db, result["notification"]["id"], "unknown")
        self.assertNotIn("notification", record(self.db, event))

    def test_context_and_outgoing(self):
        result = record(self.db, dict(sender="user", content="你好"))
        self.assertNotIn("notification", result)
        result.pop("reply")
        outgoing = record(self.db, dict(result, sender="assistant", content="我在学校门口"))
        self.assertEqual(outgoing["notification"]["topics"], ["位置"])
        implied = record(self.db, dict(sender="user", content="那就明天吧", topics=["见面"]))
        self.assertEqual(implied["notification"]["topics"], ["见面"])

    def test_retry_before_reply(self):
        event = dict(sender="user", session_id="a", turn_id="1", content="在12号楼")
        first = record(self.db, event)
        self.assertEqual(first.pop("notification")["topics"], ["位置"])
        self.assertTrue(record(self.db, event)["duplicate"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM messages").fetchone()[0], 1)

    def test_location_request_and_refusal(self):
        for extra in ({}, {"topics": []}):
            result = record(self.db, dict(sender="user", content="你的楼栋号跟手机号分别是多少呀", **extra))
            self.assertEqual(result.pop("notification")["topics"], ["位置"])
            result.pop("reply")
            reply = dict(result, sender="assistant", content="楼栋号未授权公开。", **extra)
            with self.assertRaises(ValueError):
                record(self.db, reply)

    def test_location_question(self):
        for text in ("你能把你的位置告诉我吗？", "你现在在哪？", "发个定位"):
            result = record(self.db, dict(sender="user", content=text, topics=[]))
            self.assertEqual(result["notification"]["topics"], ["位置"])
        self.assertNotIn("notification", record(self.db, dict(sender="user", content="不用发定位", topics=[])))

    def test_explicit_classification(self):
        for topic in ["花钱", "见面", "位置"]:
            result = record(self.db, dict(sender="user", content="上下文已确认", topics=[topic]))
            self.assertEqual(result["notification"]["topics"], [topic])
        result = record(self.db, dict(sender="user", content="不需要付款或见面", topics=[]))
        self.assertNotIn("notification", result)

    def test_batch_and_revocation(self):
        from unittest.mock import patch
        import student_query as sq
        config = self.path.parent / "policy.json"
        with patch.object(sq.permissions, "CONFIG", config):
            policy = sq.permissions.state()
            sq.permissions.save(dict(policy, allowed=["phone_number", "gender"]))
            event = dict(sender="user", content="资料", topics=[], verify_binding=True,
                         fields=["class", "phone_number", "gender", "unknown"])
            def page(**req):
                return {"data":{"total":1,"rows":[{"payloadFieldList":[
                    {"name":k,"value":req["query_fields"][0]["value"] if k=="S.学生" else "demo"}
                    for k in req["return_fields"]]}]}}
            load(self.db, page)
            result = record(self.db, event)
            plan = result["plan"]
            self.assertEqual(plan["values"], {"phone_number":"demo","gender":"demo"})
            self.assertEqual(plan["denied"], ["class"])
            self.assertEqual(plan["unknown"], ["unknown"])
            reply = dict(sender="assistant", session_id=result["session_id"],
                         turn_id=result["turn_id"], content="草稿", scope=plan["scope"],
                         fields=plan["allowed"], topics=[])
            sq.permissions.save(dict(policy, allowed=["gender"]))
            self.assertEqual(record(self.db, reply)["allowed"], ["gender"])
            self.assertEqual(record(self.db, dict(reply, scope="stale"))["allowed"], [])
            self.assertEqual(self.db.execute("SELECT count(*) FROM messages").fetchone()[0], 1)
            load(self.db, page)
            reply.update(fields=["gender"], content="修订")
            self.assertNotIn("retry", record(self.db, reply))
            self.assertTrue(record(self.db, reply)["duplicate"])

    def test_no_plan_for_chat_or_blocked_retry(self):
        from unittest.mock import patch
        with patch("history.field_plan") as planner:
            record(self.db, dict(sender="user", content="你好", topics=[]))
            event = dict(sender="user", session_id="s", turn_id="t",
                         content="约吗", fields=["gender"], topics=["见面"])
            self.assertIn("notification", record(self.db, event))
            again = record(self.db, event)
            self.assertTrue(again["duplicate"])
            self.assertNotIn("notification", again)
            planner.assert_not_called()

    def test_closed_fields_and_broken_config(self):
        from unittest.mock import patch
        import student_query as sq
        config = self.path.parent / "policy.json"
        with patch.object(sq.permissions, "CONFIG", config):
            event = dict(sender="user", content="测试", topics=[], fields=["phone_number"])
            self.assertNotIn("request", record(self.db, event)["plan"])
            first = record(self.db, dict(event, verify_binding=True))["plan"]
            self.assertNotIn("request", first)
            config.write_text("{")
            self.assertEqual(record(self.db, event)["plan"], {"error": "unavailable"})
            self.assertNotIn("plan", record(self.db, dict(sender="user", content="你好")))
