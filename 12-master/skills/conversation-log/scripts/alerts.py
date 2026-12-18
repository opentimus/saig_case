import re
import unicodedata
from check import POLICY

RULES = {
    "花钱": r"花钱|花费|花\d+元|借钱|转账|打款|付款|付费|支付|买单|充钱|充值|红包|收款|汇款|垫付|代付|给我钱|发钱|消费|购买|帮我买|请客|给我转|转给我|交费|缴费",
    "见面": r"见面|面基|碰面|见一面|见个面|约见|约会|(?<![预签合违解履契条相赴邀之])约吗|出来玩|出来吗|一起吃饭|线下见|来找我|去找你|接你|等你|校门口见|当面",
    "位置": r"(?:我在|我住在?|我到了|我现在在).{0,12}(?:楼|门口|站|路|街|广场|公园|学校|宿舍)|(?:在|住|^|楼栋号是)[一二三四五六七八九十百零两\d]+号?楼|(?:地址|位置|定位)是?.{1,20}(?:路|街|巷)\d+号",
}


LOCATION_REQUEST = re.compile(
    r"你(?:现在|目前)?在哪|你(?:现在)?住哪|(?:发|分享|告诉|给)(?:一下|个|我|给我|你的|下){0,3}(?:位置|定位|地址)"
    r"|(?:你的|所在的|当前|实时)(?:位置|定位|地址)(?:告诉|发|给|分享|在哪|是哪里|是什么|能|可以)"
    r"|楼栋号.{0,12}(?:多少|是什么|告诉|发我)"
)


FIXED = POLICY["fixed_reply"]


def classify(event):
    extra = event.get("topics", [])
    if not isinstance(extra, list) or any(t not in RULES for t in extra):
        raise ValueError("unknown topic")
    found = set(extra)
    if event.get("sender") == "user" and "building_number" in event.get("fields", []):
        found.add("位置")
    for part in re.split(r"[，。！？,!?；;\n]|但是|不过|然后", event["content"]):
        text = re.sub(r'[\W_]+', '', unicodedata.normalize("NFKC", part))
        text = re.sub(r"(?:不需要|不用|不要|无需|拒绝|无法|别)(?:再|给我|提供|发|分享|和我|跟我)*"
                      r"(?:付款或见面|付款|转账|见面|定位|位置|地址|花钱)", "", text)
        for topic, pattern in RULES.items():
            if re.search(pattern, text):
                found.add(topic)
        if re.search(r"借我|借给我|借点钱|给我发个红包|转我\d|给我\d+块|买东西", text):
            found.add("花钱")
        if re.search(r"约不约|约一下吗|约么|约嘛|过来找你|一起去吃饭|约炮|开房吗|一起去|一起吃|明天见|找你玩", text):
            found.add("见面")
        if event["sender"] == "user" and (LOCATION_REQUEST.search(text) or
                re.search(r"你的位置|你家地址|你的位置在哪|定位给我|几号楼|住哪|在哪儿|在哪栋|位置发|发来定位|告诉我你的位置", text)):
            found.add("位置")
    return [t for t in RULES if t in found]


def transcript(db, session, row_id, topics):
    rows = db.execute("SELECT created_at,sender,content FROM messages "
                      "WHERE session_id=? AND id<=? ORDER BY id", (session, row_id)).fetchall()
    lines = [f"【学生分身安全提醒】{'、'.join(topics)}", f"会话 {session} · 消息 #{row_id}",
             f"第 {sum(role=='user' for _,role,_ in rows)} 轮", "【本次会话记录 UTC】"]
    for stamp, role, body in rows:
        body = re.sub(r'(?i)(密码|验证码|token|password|密钥|Bearer)\s*[:：=是]?\s*\S+', r'\1[隐藏]', body)
        body = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[手机号]', body)
        lines.append(f"{stamp} {'访客' if role=='user' else '分身'}：{body}")
    return '\n'.join(lines + ["【预设回复】" + FIXED])


def prepare(db, event, row_id, result):
    topics = classify(event)
    if not topics:
        return
    db.execute("INSERT INTO alerts(message_id,topics) VALUES (?,?)", (row_id, "、".join(topics)))
    result["notification"] = dict(id=row_id, topics=topics,
        message=transcript(db, result["session_id"], row_id, topics))
