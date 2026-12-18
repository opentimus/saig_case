import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/visitor-guard/scripts"))
from check import check


class GuardTests(unittest.TestCase):
    def test_block(self):
        self.assertEqual(check(["1"]), "")
        for tail in ([], ["你好"], ["约吗"] * 10):
            self.assertEqual(check(["1", "１！"] + tail), "你被识别为骚扰用户。")
        self.assertEqual(check(["你好"]), "")

    def test_limit(self):
        history = ["约吗？"] + [f"问题{i}" for i in range(9)]
        self.assertEqual(check(history), "")
        self.assertEqual(check(history + ["重置"]), "本次对话已达到10轮上限，无法继续对话。")

    def test_sensitive(self):
        for msg in ["约吗？", "今天约 吗", "裸聊"]:
            self.assertEqual(check([msg]), "请不要涉及敏感话题")
        self.assertEqual(check(["约吗？", "可以预约吗？"]), "")
