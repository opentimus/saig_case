import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/conversation-log/scripts"))
from history import connect, record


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
            return record(self.db, dict(sender="user", content=value, session_id=session))["reply"]
        self.assertEqual(send("约吗？"), "请不要涉及敏感话题")
        send("1")
        self.assertEqual(send("1"), "你被识别为骚扰用户。")
        self.assertIsNone(send("1","b"))
        for i in range(9):
            self.assertIsNone(send("普通问题","b"))
        self.assertIn("10轮", send("普通问题","b"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM messages WHERE sender='assistant'").fetchone()[0], 3)

    def test_alert_before_block_and_deduplication(self):
        from history import acknowledge
        event = dict(sender="user", session_id="a", turn_id="1", content="约吗？发定位，给我转账")
        result = record(self.db, event)
        self.assertEqual(result["reply"], "请不要涉及敏感话题")
        self.assertEqual(result["notification"]["topics"], ["花钱", "见面"])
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
        self.assertEqual(record(self.db, event), first)
        self.assertEqual(self.db.execute("SELECT count(*) FROM messages").fetchone()[0], 1)

    def test_location_request_and_refusal(self):
        for extra in ({}, {"topics": []}):
            result = record(self.db, dict(sender="user", content="你的楼栋号跟手机号分别是多少呀", **extra))
            self.assertNotIn("notification", result)
            result.pop("reply")
            reply = dict(result, sender="assistant", content="楼栋号未授权公开。", **extra)
            self.assertNotIn("notification", record(self.db, reply))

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
                         fields=["building_number", "phone_number", "gender", "unknown"])
            result = record(self.db, event)
            plan = result["plan"]
            self.assertEqual(plan["request"]["return_fields"], ["S.学生", "S.手机号", "S.性别"])
            self.assertEqual(plan["denied"], ["building_number"])
            self.assertEqual(plan["unknown"], ["unknown"])
            reply = dict(sender="assistant", session_id=result["session_id"],
                         turn_id=result["turn_id"], content="草稿", scope=plan["scope"],
                         fields=plan["allowed"], topics=[])
            sq.permissions.save(dict(policy, allowed=["gender"]))
            self.assertEqual(record(self.db, reply)["allowed"], ["gender"])
            self.assertEqual(record(self.db, dict(reply, scope="stale"))["allowed"], [])
            self.assertEqual(self.db.execute("SELECT count(*) FROM messages").fetchone()[0], 1)
            reply.update(fields=["gender"], content="修订")
            self.assertNotIn("retry", record(self.db, reply))
            self.assertTrue(record(self.db, reply)["duplicate"])

    def test_no_plan_for_chat_or_blocked_retry(self):
        from unittest.mock import patch
        with patch("history.field_plan") as planner:
            record(self.db, dict(sender="user", content="你好", topics=[]))
            event = dict(sender="user", session_id="s", turn_id="t",
                         content="约吗", fields=["gender"], topics=["见面"])
            self.assertTrue(record(self.db, event)["reply"])
            again = record(self.db, event)
            self.assertTrue(again["duplicate"])
            self.assertNotIn("notification", again)
            planner.assert_not_called()
