import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
for skill in ("conversation-log", "conversation-query"):
    sys.path.insert(0, str(ROOT/"skills"/skill/"scripts"))
from history import connect, record, student_cache
from runtime import process, NotDelivered, load
from report import report


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = connect(Path(tmp.name)/"test.db")
        self.addCleanup(self.db.close)
        self.send = Mock(return_value={"messageId":"demo"})
        config = patch.object(student_cache.permissions, "CONFIG", Path(tmp.name)/"policy")
        config.start()
        self.addCleanup(config.stop)
        p = student_cache.permissions
        p.save(dict(p.state(), allowed=["phone_number"]))

    def ask(self, text, **kw):
        return process(self.db, dict({"sender":"user","content":text,"session_id":"x","topics":[]}, **kw), self.send)

    def test_transcript_and_dedup(self):
        self.ask("另一位访客", session_id="y")
        turn = self.ask("我的密码是SECRET")
        record(self.db, dict(sender="assistant",session_id="x",turn_id=turn["turn_id"],content="收到"))
        event = dict(fields=["building_number"], turn_id="risk")
        result = self.ask("借我100块，约吗，楼栋号多少", **event)
        self.assertEqual(result["reply"], "我需要问问我的主任。")
        self.assertNotIn("plan", result)
        message = self.send.call_args.kwargs["message"]
        for item in ("花钱、见面、位置","收到","楼栋号多少","[隐藏]"):
            self.assertIn(item, message)
        for item in ("另一位访客","SECRET"):
            self.assertNotIn(item, message)
        self.assertTrue(self.ask("借我100块，约吗，楼栋号多少", **event)["duplicate"])
        self.send.assert_called_once()
        self.assertEqual(len(report(self.db, kind="alerts", status="sent", topic="位置")),1)
        self.assertEqual(len(report(self.db, kind="messages", session_id="x")),4)
        self.assertFalse(report(self.db, kind="messages", session_id="' OR 1=1 --"))
        self.assertEqual(report(self.db, days=1)[0][:3], (2,3,1))

    def test_outcomes(self):
        self.send.side_effect = [NotDelivered(),NotDelivered(),TimeoutError()]
        for text in ["转账","你在哪里"]:
            self.assertEqual(self.ask(text)["reply"], "我需要问问我的主任。")
        self.assertEqual(self.send.call_count,3)
        self.assertEqual([r[-3:] for r in report(self.db,kind="alerts")],
                         [("unknown",None,0),("failed",None,1)])

    def test_limit_and_safety(self):
        for i in range(10):
            with self.db:
                self.db.execute("UPDATE messages SET created_at=datetime(created_at,'-20 seconds')")
            self.assertIsNone(self.ask("问题"+str(i))["reply"])
        self.assertIn("10轮", self.ask("继续")["reply"])
        self.assertEqual(self.ask("发个定位")["reply"], "我需要问问我的主任。")
        self.send.assert_called_once()
        self.assertIsNone(self.ask("继续",session_id="new")["reply"])

    def test_flood(self):
        for i in range(4):
            self.assertIsNone(self.ask("测试"+str(i))["reply"])
        self.assertIn("骚扰",self.ask("高频")["reply"])
        self.assertEqual(self.ask("一起吃饭")["reply"], "我需要问问我的主任。")

    def test_cache_invalidation(self):
        def page(**kw):
            return {"data":{"total":1,"rows":[{"payloadFieldList":[
                {"name":"S.学生","value":[{"text":kw["query_fields"][0]["value"]}]},
                {"name":"S.手机号","value":"demo"},
                {"name":"S.班级","value":"not allowed"}]}]}}
        self.assertEqual(load(self.db,page)["count"],1)
        self.assertEqual(self.ask("手机号",fields=["phone_number"])["plan"]["values"],{"phone_number":"demo"})
        with self.assertRaises(TimeoutError):
            load(self.db, Mock(side_effect=TimeoutError()))
        self.assertFalse(self.ask("号码",fields=["phone_number"])["plan"]["values"])
        for total in (0,2):
            with self.assertRaises(ValueError):
                load(self.db, lambda **kw: {"data":{"total":total,"rows":[]}})
        self.assertEqual(report(self.db,kind="sync")[0][1],"failed")

    def test_concurrent_sync(self):
        old = student_cache.begin(self.db)
        student_cache.begin(self.db)
        with self.assertRaisesRegex(ValueError,"stale"):
            student_cache.finish(self.db, old)
