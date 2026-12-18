"""对同一访客本会话的有序消息进行无状态判定。"""
import json
import re
import sys
from pathlib import Path
from difflib import SequenceMatcher

POLICY = json.loads((Path(__file__).resolve().parents[3]/"config/safety-policy.yaml").read_text())
import unicodedata

BLOCK = "你被识别为骚扰用户。"
LIMIT = f"本次对话已达到{POLICY['max_turns']}轮上限，无法继续对话。"
SENSITIVE = "请不要涉及敏感话题"


def normalize(text):
    return re.sub(r'[\W_]+', '', unicodedata.normalize('NFKC', text).casefold())


def check(messages, times=None):
    if not isinstance(messages, list) or not messages:
        raise ValueError("需要本会话访客消息列表")
    previous = None
    streak = 1
    burst = POLICY["max_messages"]
    for turn, message in enumerate(messages, 1):
        if turn > POLICY["max_turns"]:
            return LIMIT
        value = normalize(message)
        if value == previous and re.fullmatch(r'(?:[0-9]{1,6}|哈+|啊+|嘿+|喂+|在吗)', value):
            return BLOCK
        similar = previous is not None and (previous == value or
            SequenceMatcher(None, previous[:256], value[:256]).ratio() >= .92)
        streak = streak + 1 if similar else 1
        if streak >= POLICY["consecutive_duplicates"]:
            return BLOCK
        if times and turn >= burst and times[turn-1] - times[turn-burst] <= POLICY["window_seconds"]:
            return BLOCK
        previous = value
    if re.search(r'(?<![预签合违解履契条相赴邀之])约(?:一下|不约)?[吗么嘛]|约炮|裸聊|开房吗', previous):
        return SENSITIVE
    return ""


if __name__ == "__main__":
    print(json.dumps({"reply": check(json.load(sys.stdin))}, ensure_ascii=False))
