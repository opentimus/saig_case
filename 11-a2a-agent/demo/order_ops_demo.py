#!/usr/bin/env python3
"""模拟运营演示：开学季选课教材履约（Timus A2A Profile 1.0 · P1 mailbox）。

一条命令跑完三个 Agent 的完整 A2A 流程（发现→握手→配置索引→下单→履约→登记→异常→撤单→结算）：
    python3 demo/order_ops_demo.py

每个动作步骤（[01]…[23]）完成后，由该步骤的动作方 Agent 调用**自己的** agent-im 通知下发
（frand → notify_agent.py send PMO；elis → notify.py send；grace → notify_agent.py send SALES）。
通知脚本在隔离的演示 HOME 里运行（其 task-log 记到演示 HOME 的 tasks.db，不碰真实 tasks.db），
凭证只从本机既有 notify.env / .env.local 只读注入环境变量，不打印、不入库。

默认使用独立演示 HOME：~/.timus-a2a-demo（不碰真实 ~/.timus/<agent>/a2a.db），
每次运行前自动清空重建；跑完现场保留，可用 ./demo/a2a-demo 手工接着试。
--no-notify 只跑协议，不调用任何 agent-im 通知。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A = "frand-timus-expert"   # 下单方 buyer
B = "elis-timus-expert"    # 接单履约方 fulfiller
C = "grace-timus-expert"   # 接单登记方 registrar

SCRIPTS = {
    A: ROOT / "frand-eas-learn-expert" / "skills" / "a2a" / "scripts" / "a2a.py",
    B: ROOT / "elis-eas-education-expert" / "skills" / "a2a" / "scripts" / "a2a.py",
    C: ROOT / "grace-dev-project-expert" / "skills" / "a2a" / "scripts" / "a2a.py",
}
SHORT = {A: "frand", B: "elis", C: "grace"}

# 每个 Agent 自己的通知下发脚本（skills/agent-im）：(脚本路径, 参数, 绑定目标)
NOTIFY = {
    A: (ROOT / "frand-eas-learn-expert" / "skills" / "agent-im" / "scripts" / "notify_agent.py",
        ["send", "PMO"], "PMO"),
    B: (ROOT / "elis-eas-education-expert" / "skills" / "agent-im" / "scripts" / "notify.py",
        ["send"], "PM"),
    C: (ROOT / "grace-dev-project-expert" / "skills" / "agent-im" / "scripts" / "notify_agent.py",
        ["send", "SALES"], "SALES"),
}
ROLE = {A: "buyer 下单方", B: "fulfiller 接单履约方", C: "registrar 接单登记方"}

INDEX_KEY = "order.elective/v1"
W = 78


# --------------------------------------------------------------------- 输出工具

def banner(title: str) -> None:
    print("\n" + "═" * W)
    print(" " + title)
    print("═" * W)


def note(text: str = "") -> None:
    print(text)


def item(label: str, value: str) -> None:
    print("   %-22s %s" % (label + "：", value))


def _read_env_file(path: Path) -> dict:
    """只读解析 KEY=VALUE 凭证文件（不打印、不落盘）。"""
    values = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _notify_credentials() -> dict:
    """读本机既有凭证（环境变量优先，其次各 Agent 自己的 notify.env），仅用于注入通知脚本。"""
    home = Path.home()
    elis = _read_env_file(home / ".timus" / "elis-timus-expert" / "notify.env")
    grace = _read_env_file(home / ".timus" / "grace-timus-expert" / "notify.env")
    conn = _read_env_file(home / ".workbuddy" / "mcp-servers" / "timus-runtime-connector" / ".env.local")
    return {
        "base": (os.environ.get("API_BASE_URL") or elis.get("API_BASE_URL")
                 or grace.get("API_BASE_URL") or conn.get("API_BASE_URL") or ""),
        "agent_im": os.environ.get("AGENT_IM_TOKEN") or grace.get("AGENT_IM_TOKEN") or "",
        "elis": (os.environ.get("TIMUS_ELIS_NOTIFY_TOKEN") or os.environ.get("CLIENT_TOKEN")
                 or elis.get("TIMUS_ELIS_NOTIFY_TOKEN") or elis.get("CLIENT_TOKEN")
                 or conn.get("CLIENT_TOKEN") or ""),
    }


# --------------------------------------------------------------------- 运行封装

class Demo:
    def __init__(self, home: Path, notify: bool = True):
        self.home = home
        self.step_no = 0
        self.notify_on = notify
        self.creds = _notify_credentials() if notify else {}
        self.notifications: list[dict] = []
        self._pending: list[tuple[int, str]] = []

    # ---- 调 a2a.py（隔离 HOME）
    def run(self, agent: str, *args: str):
        env = dict(os.environ, HOME=str(self.home))
        p = subprocess.run([sys.executable, str(SCRIPTS[agent]), *args], env=env,
                           capture_output=True, text=True)
        if p.returncode != 0:
            print(p.stdout)
            print(p.stderr, file=sys.stderr)
            raise SystemExit("命令失败：%s %s" % (SHORT[agent], " ".join(args)))
        return json.loads(p.stdout) if p.stdout.strip() else {}

    # ---- 一个动作步骤：先把上一步动作方的通知发掉，再打印本步标题
    # msg: 本次要下发的业务文案（订单信息）。可以是 str，或 {agent: str} 逐个动作方定制；
    #      不传时退回步骤标题，绝不发「你好啊」这种无信息量的问候。
    def step(self, text: str, actors: tuple = (), msg=None):
        self.flush()
        self.step_no += 1
        print("\n[%02d] %s" % (self.step_no, text))
        self._pending = []
        for a in actors:
            if isinstance(msg, dict):
                m = msg.get(a) or msg.get("*") or text
            else:
                m = msg or text
            self._pending.append((self.step_no, a, m))

    # ---- 当前步骤的动作方各自调用自己的 agent-im 通知下发
    def flush(self) -> None:
        pending, self._pending = self._pending, []
        for no, agent, msg in pending:
            self.notify(no, agent, msg)

    def notify(self, no: int, agent: str, msg: str) -> None:
        script, args, target = NOTIFY[agent]
        label = "[%02d] %s 通知下发（agent-im → %s）" % (no, SHORT[agent], target)
        if not self.notify_on:
            print("   📣 %s：跳过（--no-notify）" % label)
            return
        env = dict(os.environ, HOME=str(self.home))
        if self.creds.get("base"):
            env["API_BASE_URL"] = self.creds["base"]
        if self.creds.get("agent_im"):
            env["AGENT_IM_TOKEN"] = self.creds["agent_im"]
        if self.creds.get("elis"):
            env["TIMUS_ELIS_NOTIFY_TOKEN"] = self.creds["elis"]
            env.setdefault("CLIENT_TOKEN", self.creds["elis"])
        p = subprocess.run([sys.executable, str(script), *args, "--message", msg], env=env,
                           capture_output=True, text=True)
        message_id = ""
        if p.returncode == 0 and p.stdout.strip():
            try:
                out = json.loads(p.stdout)
            except ValueError:
                out = {}
            message_id = out.get("messageId") or ""
            if not message_id and isinstance(out.get("response"), dict):
                message_id = out["response"].get("data") or ""
        if p.returncode == 0 and message_id:
            self.notifications.append({"step": no, "agent": agent, "target": target, "msg": msg,
                                       "ok": True, "id": message_id, "err": ""})
            print("   📣 %s：已发送 ｜ messageId=%s" % (label, message_id))
            print("      内容：%s" % msg)
            return
        lines = [x for x in (p.stderr or p.stdout or "").strip().splitlines() if x.strip()]
        err = lines[-1] if lines else "exit=%s" % p.returncode
        if len(err) > 140:
            err = err[:137] + "…"
        self.notifications.append({"step": no, "agent": agent, "target": target, "msg": msg,
                                   "ok": False, "id": "", "err": err})
        print("   ⚠️  %s：失败 ｜ %s" % (label, err))
        print("      内容：%s" % msg)

    # ---- 取某 Agent 最近一次 out 方向的某方法响应
    def last_out(self, agent: str, method: str):
        for m in self.run(agent, "messages", "--direction", "out", "--limit", "80", "--full"):
            if m.get("method") == method:
                return m
        return None

    # ---- 取某 Agent 信箱 archive 里最近一个信封
    def archive_envelope(self, agent: str, method=None, kind=None):
        arch = self.home / ".timus" / agent / "mailbox" / "archive"
        for f in sorted(arch.glob("*.json"), reverse=True):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if (method is None or d.get("method") == method) and (kind is None or d.get("kind") == kind):
                return d
        return None


# --------------------------------------------------------------------- 演示脚本

def phase_setup(d: Demo) -> None:
    banner("幕 0 · 开场：三个 Agent 各自初始化自己的数据库 / 消息通道 / 元数据")
    d.step("三个 Agent 各自 init 自己的 a2a.db / mailbox / 元数据", actors=(A, B, C), msg={
        A: "开学季选课教材履约｜frand（下单方）初始化完成：a2a.db + mailbox 就绪，待下单 3 笔",
        B: "开学季选课教材履约｜elis（接单履约方）初始化完成：a2a.db + mailbox 就绪，待接单校验名额",
        C: "开学季选课教材履约｜grace（接单登记方）初始化完成：a2a.db + mailbox 就绪，待接单登记待办",
    })
    for a in (A, B, C):
        r = d.run(a, "init")
        item("%s（%s）" % (SHORT[a], ROLE[a]), "%s → %s" % (r["db"], r["mailbox"]))
    note("\n   说明：a2a.db 与 mailbox 各自独立（700/600）；既有 tasks.db 完全不动。")


def phase_discover(d: Demo) -> dict:
    banner("幕 1 · 发现与握手：A 找到 B/C，拿到它们的初始化配置与消息通道")
    d.step("A 读注册表发现 Agent（a2a.py list）", actors=(A,),
           msg="开学季选课教材履约｜frand 读注册表：发现 elis（接单履约方）、grace（接单登记方）")
    for x in d.run(A, "list")["agents"]:
        item(x["agentId"], "%s  ｜  channel=%s" % (x["roleName"], x["channel"]["address"]))

    d.step("A 向 B、C 发起握手（agent.handshake：一次拿 Card + config + channel + permissions）", actors=(A,),
           msg="开学季选课教材履约｜frand 向 elis、grace 发起 A2A 握手：取回 Card、初始化配置、消息通道与权限")
    for peer in (B, C):
        d.run(A, "handshake", peer)
        item("handshake → %s" % SHORT[peer], "queued（信封写入对方 mailbox/inbox）")

    d.step("B、C 各自 inbox：处理握手请求并自动回响应", actors=(B, C), msg={
        B: "开学季选课教材履约｜elis 应答 frand 握手：返回履约 Card、配置与权限（可接单）",
        C: "开学季选课教材履约｜grace 应答 frand 握手：返回登记 Card、配置与权限（可接单）",
    })
    for a in (B, C):
        r = d.run(a, "inbox")
        item("%s inbox" % SHORT[a], "处理 %d 封（%s）" % (
            r["count"], ",".join(h.get("method", "?") for h in r["handled"])))

    d.step("A inbox：吸收 B/C 的握手响应 → 记入 peers（对端 Card / 初始化配置 / 权限）", actors=(A,),
           msg="开学季选课教材履约｜frand 握手完成：peers=[elis, grace]，可向二者派单")
    r = d.run(A, "inbox")
    item("A inbox", "吸收 %d 封响应" % r["count"])
    for p in d.run(A, "peers"):
        item("peers.%s" % SHORT[p["agentId"]],
             "config=%s ｜ 权限 collections=%s" % (p["configKeys"], list(p["permissions"]["collections"].keys())))
    return {"peers": d.run(A, "peers")}


def phase_config(d: Demo) -> None:
    banner("幕 2 · 运营配置：A 写路由索引 + 建订单资源")
    d.step("A 配置路由索引 index/%s（谁接单、为什么接）" % INDEX_KEY, actors=(A,),
           msg="开学季选课教材履约｜frand 配置路由索引 %s：订单 → elis 校验名额排课 / grace 登记待办" % INDEX_KEY)
    d.run(A, "md", "create", "index", INDEX_KEY, "--value", json.dumps({
        "targets": [
            {"agent": B, "role": "fulfiller", "purpose": "校验名额并排课"},
            {"agent": C, "role": "registrar", "purpose": "登记教材/服务待办"},
        ],
        "payloadRef": "data.order",
    }, ensure_ascii=False))
    item("index/%s" % INDEX_KEY, "version=1（targets=elis,grace；payloadRef=data.order）")


def make_order(seq: str, student: str, course: str, quantity: int, amount: int = 0) -> dict:
    return {"orderId": "ORD-20261218-" + seq, "student": student, "course": course,
            "quantity": quantity, "amount": amount, "status": "created"}


def order_payload(order: dict) -> str:
    return json.dumps({k: order[k] for k in ("orderId", "student", "course", "quantity")},
                      ensure_ascii=False)


def omsg(order: dict, who: str, text: str) -> str:
    """订单信息通知文案：订单号 / 学生 / 课程 / 数量 + 动作方 + 发生了什么。"""
    return "订单 %s｜%s·%s×%s｜%s：%s" % (
        order["orderId"], order["student"], order["course"], order["quantity"], who, text)


def phase_order_1(d: Demo) -> dict:
    banner("幕 3 · 订单 1（正常履约）：A 下单 → B 校验名额回写 → C 登记待办 → 双方回执")
    order = make_order("0001", "张三", "宏观经济学", 1)
    key, ctx = order["orderId"], "ctx_" + order["orderId"]
    d.run(A, "md", "create", "data.order", key, "--value", json.dumps(order, ensure_ascii=False))

    d.step("A 按索引把订单推送到 B、C 的消息通道（message.send，同一 contextId）", actors=(A,),
           msg=omsg(order, "frand 下单", "已推送到 elis、grace 消息通道，等待接单"))
    for peer, role in ((B, "fulfiller"), (C, "registrar")):
        d.run(A, "send", peer, "--context", ctx, "--text", "订单 %s：请%s" % (
            key, "校验名额" if peer == B else "登记待办"),
            "--data", order_payload(order),
            "--metadata", json.dumps({"targetRole": role, "payloadRef": "data.order/" + key},
                                     ensure_ascii=False))
    d.step("B、C 各自 inbox：收单并建 Task（submitted），自动回响应带 taskId", actors=(B, C), msg={
        B: omsg(order, "elis 接单", "已收单建 Task（submitted），开始校验名额并排课"),
        C: omsg(order, "grace 接单", "已收单建 Task（submitted），开始登记教材待办"),
    })
    for a in (B, C):
        d.run(a, "inbox")
        t = d.run(a, "tasks")[0]
        item("%s 建单" % SHORT[a], "taskId=%s  state=%s" % (t["id"], t["status"]["state"]))
    d.step("A inbox：吸收 B/C 响应，拿到两个对端的 taskId", actors=(A,),
           msg=omsg(order, "frand 收单回执", "已收到 elis、grace 接单响应，拿到两个 taskId"))
    d.run(A, "inbox")
    atasks = d.run(A, "tasks")
    for t in atasks:
        item("A 侧任务", "%s ↔ %s  state=%s" % (t["id"], SHORT[t["metadata"]["peer"]], t["status"]["state"]))

    env = d.archive_envelope(B, method="message.send", kind="request")
    d.step("查看一封真实落地信封（B 收到的 message.send；只读落盘文件，无动作方 Agent）")
    note(json.dumps(env, ensure_ascii=False, indent=2))

    # B 反向读 A 的订单（协议 metadata.get）
    d.step("B 反向对 A 做 metadata.get：读取订单 + etag（协议，不是读 A 的库）", actors=(B, A), msg={
        B: omsg(order, "elis 查单", "已通过协议读取订单与 etag，准备回写名额校验结果"),
        A: omsg(order, "frand 响应查单", "已应答 elis 的 metadata.get，返回订单与 etag"),
    })
    d.run(B, "md", "get", "data.order", key, "--agent", A)
    d.run(A, "inbox")
    d.run(B, "inbox")
    got = d.last_out(B, "metadata.get")
    res = got["response"]["result"]["resource"]
    etag1 = res["etag"]
    item("B 读到", "value=%s  etag=%s  version=%s" % (
        json.dumps(res["value"], ensure_ascii=False), etag1, res["version"]))

    # B 用 etag 写回履约结果
    d.step("B 带 ifMatch（etag）回写履约结果：status=confirmed + 排课结果", actors=(B, A), msg={
        B: omsg(order, "elis 履约", "名额校验通过，已回写 status=confirmed，排课：经管1班 王老师"),
        A: omsg(order, "frand 收履约结果", "已收到 elis 回写：status=confirmed，经管1班 王老师"),
    })
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", etag1,
          "--patch", json.dumps({"status": "confirmed", "seatCheck": "ok",
                                 "allocations": [{"className": "经管1班", "teacher": "王老师"}]},
                                ensure_ascii=False))
    d.run(A, "inbox")
    d.run(B, "inbox")
    after = d.run(A, "md", "get", "data.order", key)["resource"]
    item("A 的订单", "version=%s  etag=%s  updatedBy=%s  status=%s" % (
        after["version"], after["etag"], after["updatedBy"], after["value"]["status"]))

    # C 反向在 A 的 data.order_note 建登记备注
    d.step("C 反向对 A 做 metadata.create：在 data.order_note 登记待办", actors=(C, A), msg={
        C: omsg(order, "grace 登记", "已建数据待办 TODO-7781：教材采购·宏观经济学（P1）"),
        A: omsg(order, "frand 收登记", "已收到 grace 登记的待办 TODO-7781（data.order_note）"),
    })
    d.run(C, "md", "create", "data.order_note", key + "-grace", "--agent", A, "--value",
          json.dumps({"todoId": "TODO-7781", "title": "教材采购：宏观经济学",
                      "owner": "格瑞斯", "priority": "P1"}, ensure_ascii=False))
    d.run(A, "inbox")
    d.run(C, "inbox")
    item("A 的 data.order_note", str([n["key"] for n in d.run(A, "md", "list", "--collection", "data.order_note")["items"]]))

    # B、C 推进任务状态，终态自动回发 task.status 事件
    d.step("B、C 推进任务状态：working → completed（带制品），终态自动回发 task.status 事件", actors=(B, C), msg={
        B: omsg(order, "elis 完成", "任务 working→completed，制品 fulfillment：已分班 经管1班 王老师"),
        C: omsg(order, "grace 完成", "任务 completed，制品 registration：教程待办 TODO-7781 已登记"),
    })
    bt = [t for t in d.run(B, "tasks") if t["contextId"] == ctx][0]["id"]
    ct = [t for t in d.run(C, "tasks") if t["contextId"] == ctx][0]["id"]
    d.run(B, "task", "update", bt, "--state", "working", "--summary", "已接单，校验名额中")
    d.run(B, "task", "update", bt, "--state", "completed", "--summary", "名额校验通过，已分班：经管1班 王老师",
          "--artifact", 'fulfillment={"seatCheck":"ok","status":"confirmed","allocations":[{"className":"经管1班","teacher":"王老师"}]}')
    d.run(C, "task", "update", ct, "--state", "completed", "--summary", "已登记教材待办 TODO-7781",
          "--artifact", 'registration={"todoId":"TODO-7781","title":"教材采购：宏观经济学","priority":"P1"}')
    d.step("A inbox：吸收 3 条 task.status 事件，两个任务变 completed，带 artifacts", actors=(A,),
           msg=omsg(order, "frand 收完成回执", "elis、grace 任务均 completed，已吸收 fulfillment/registration 制品"))
    d.run(A, "inbox")
    for t in d.run(A, "tasks"):
        if t["contextId"] == ctx:
            item("A 的任务 %s" % SHORT[t["metadata"]["peer"]],
                 "state=%s  artifact=%s" % (t["status"]["state"],
                                            t["artifacts"][0]["name"] if t["artifacts"] else "-"))
    return {"order": order, "key": key, "ctx": ctx, "etag1": etag1, "bt": bt, "ct": ct}


def phase_anomaly(d: Demo, s: dict) -> None:
    banner("幕 4 · 异常与风控：越权拒绝 / etag 冲突重试 / 幂等重放")
    key = s["key"]

    d.step("C 想直接改 A 的 data.order → ACL 拒绝（forbidden）", actors=(C, A), msg={
        C: omsg(s["order"], "grace 越权被拒", "尝试直接改 data.order 被 ACL 拒绝（forbidden），未改动订单"),
        A: omsg(s["order"], "frand 拦截越权", "已拒绝 grace 对 data.order 的越权写请求（forbidden）"),
    })
    d.run(C, "md", "update", "data.order", key, "--agent", A, "--patch", '{"status":"hacked"}')
    d.run(A, "inbox")
    d.run(C, "inbox")
    err = d.last_out(C, "metadata.update")["error"]
    item("C 被拒", "%s ｜ %s ｜ details=%s" % (err["code"], err["message"], err.get("details")))

    d.step("B 用过期的 etag 再改一次 → etag_mismatch，回带 currentEtag，按新 etag 重试成功", actors=(B, A), msg={
        B: omsg(s["order"], "elis 冲突重试", "过期 etag 被拒（etag_mismatch），按最新 etag 重试成功，已写入 confirmedAt/checkedBy"),
        A: omsg(s["order"], "frand 处理冲突写", "已回带 currentEtag，elis 按新 etag 重试写回成功"),
    })
    d.run(B, "md", "update", "data.order", key, "--agent", A,
          "--if-match", 'W/"stale-etag-000000"', "--patch", '{"status":"confirmed"}')
    d.run(A, "inbox")
    d.run(B, "inbox")
    err = d.last_out(B, "metadata.update")["error"]
    item("冲突返回", "%s ｜ details=%s" % (err["code"], err.get("details")))
    fresh = err["details"]["currentEtag"]
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", fresh,
          "--patch", json.dumps({"confirmedAt": "2026-12-18 10:00:00", "checkedBy": "王老师"},
                                ensure_ascii=False))
    d.run(A, "inbox")
    d.run(B, "inbox")
    r = d.run(A, "md", "get", "data.order", key)["resource"]
    item("重试成功", "version=%s  status=%s  %s" % (
        r["version"], r["value"]["status"], json.dumps({k: r["value"][k] for k in ("confirmedAt", "checkedBy")}, ensure_ascii=False)))

    d.step("幂等：同一 messageId 重放两次 message.send → B 只建一个任务", actors=(A, B), msg={
        A: "幂等重放测试｜frand 同一 messageId 连发两次 message.send（ctx_IDEMPOTENT_DEMO）",
        B: "幂等重放测试｜elis 收到两次重复投递：同一 messageId 只建一个任务，未重复建单",
    })
    params = json.dumps({"message": {
        "messageId": "msg_IDEMPOTENT_DEMO_0001", "contextId": "ctx_IDEMPOTENT_DEMO",
        "role": "user", "parts": [{"text": "重复投递测试：同 messageId 只建一单"}]}}, ensure_ascii=False)
    for i in (1, 2):
        d.run(A, "call", B, "message.send", "--params", params)
        d.run(B, "inbox")
        d.run(A, "inbox")
        tid = None
        for m in d.run(A, "messages", "--direction", "out", "--limit", "10", "--full"):
            if m.get("method") == "message.send" and m.get("response"):
                rr = m["response"].get("result") or {}
                if isinstance(rr.get("task"), dict):
                    tid = rr["task"]["id"]
        item("第 %d 次重放" % i, "返回 taskId=%s" % tid)
    n = sum(1 for t in d.run(B, "tasks") if t["contextId"] == "ctx_IDEMPOTENT_DEMO")
    item("B 侧任务数", "%d（重放未重复建单）" % n)


def phase_order_2(d: Demo) -> None:
    banner("幕 5 · 订单 2（名额已满）：B 回写 waitlisted，C 登记候补补货待办")
    order = make_order("0002", "李四", "微观经济学", 1)
    key, ctx = order["orderId"], "ctx_" + order["orderId"]
    d.run(A, "md", "create", "data.order", key, "--value", json.dumps(order, ensure_ascii=False))
    for peer, role in ((B, "fulfiller"), (C, "registrar")):
        d.run(A, "send", peer, "--context", ctx, "--text", "订单 %s：请处理" % key,
              "--data", order_payload(order),
              "--metadata", json.dumps({"targetRole": role, "payloadRef": "data.order/" + key},
                                       ensure_ascii=False))
    for a in (B, C):
        d.run(a, "inbox")
    d.run(A, "inbox")

    d.step("B 读 A 的订单 → 名额已满 → 带 etag 回写 status=waitlisted", actors=(B, A), msg={
        B: omsg(order, "elis 名额已满", "名额校验 full，已回写 status=waitlisted（候补第 3 位）"),
        A: omsg(order, "frand 收候补结果", "elis 已回写 status=waitlisted，seatCheck=full，waitlistNo=3"),
    })
    d.run(B, "md", "get", "data.order", key, "--agent", A)
    d.run(A, "inbox")
    d.run(B, "inbox")
    etag = d.last_out(B, "metadata.get")["response"]["result"]["resource"]["etag"]
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", etag,
          "--patch", json.dumps({"status": "waitlisted", "seatCheck": "full", "waitlistNo": 3},
                                ensure_ascii=False))
    d.run(A, "inbox")
    d.run(B, "inbox")
    item("A 的订单", json.dumps(d.run(A, "md", "get", "data.order", key)["resource"]["value"],
                              ensure_ascii=False))

    d.step("C 登记候补补货待办（data.order_note），B/C 任务置 completed 并回执", actors=(C, B, A), msg={
        C: omsg(order, "grace 登记候补", "已建候补补货待办 TODO-7782（P0），任务 completed"),
        B: omsg(order, "elis 转候补完成", "任务 completed，制品 fulfillment：候补第 3 位，待补货"),
        A: omsg(order, "frand 收候补回执", "elis、grace 任务均 completed，候补待办 TODO-7782 已登记"),
    })
    d.run(C, "md", "create", "data.order_note", key + "-grace", "--agent", A, "--value",
          json.dumps({"todoId": "TODO-7782", "title": "微观经济学候补补货",
                      "owner": "格瑞斯", "priority": "P0"}, ensure_ascii=False))
    d.run(A, "inbox")
    d.run(C, "inbox")
    bt = [t for t in d.run(B, "tasks") if t["contextId"] == ctx][0]["id"]
    ct = [t for t in d.run(C, "tasks") if t["contextId"] == ctx][0]["id"]
    d.run(B, "task", "update", bt, "--state", "completed", "--summary", "名额已满，已转候补（第 3 位）",
          "--artifact", 'fulfillment={"seatCheck":"full","status":"waitlisted","waitlistNo":3}')
    d.run(C, "task", "update", ct, "--state", "completed", "--summary", "已登记候补补货待办 TODO-7782",
          "--artifact", 'registration={"todoId":"TODO-7782","priority":"P0"}')
    d.run(A, "inbox")
    for t in d.run(A, "tasks"):
        if t["contextId"] == ctx:
            item("A 的任务 %s" % SHORT[t["metadata"]["peer"]], "state=%s" % t["status"]["state"])


def phase_order_3(d: Demo) -> None:
    banner("幕 6 · 订单 3（用户撤单）：A 取消任务 → 双向 canceled，订单资源置 cancelled")
    order = make_order("0003", "王五", "计量经济学", 1)
    key, ctx = order["orderId"], "ctx_" + order["orderId"]
    d.step("A 建订单并推送给 B、C，B/C 收单建 Task，A 收响应", actors=(A, B, C), msg={
        A: omsg(order, "frand 下单", "已建 data.order 并推送到 elis、grace 消息通道"),
        B: omsg(order, "elis 接单", "已收单建 Task（submitted），等待履约"),
        C: omsg(order, "grace 接单", "已收单建 Task（submitted），等待登记待办"),
    })
    d.run(A, "md", "create", "data.order", key, "--value", json.dumps(order, ensure_ascii=False))
    for peer, role in ((B, "fulfiller"), (C, "registrar")):
        d.run(A, "send", peer, "--context", ctx, "--text", "订单 %s：请处理" % key,
              "--data", order_payload(order),
              "--metadata", json.dumps({"targetRole": role, "payloadRef": "data.order/" + key},
                                       ensure_ascii=False))
    for a in (B, C):
        d.run(a, "inbox")
    d.run(A, "inbox")

    d.step("A 对两个对端任务执行 task cancel（带 contextId 的通知事件发往 B、C）", actors=(A,),
           msg=omsg(order, "frand 用户撤单", "已对 elis、grace 任务执行 task cancel，并广播 task.status(canceled)"))
    a_ctx = [t for t in d.run(A, "tasks") if t["contextId"] == ctx]
    for t in a_ctx:
        d.run(A, "task", "cancel", t["id"])
        item("A cancel", "%s（对端 %s）" % (t["id"], SHORT[t["metadata"]["peer"]]))
    d.step("B、C inbox：吸收 task.status(canceled) 事件，各自任务变 canceled", actors=(B, C), msg={
        B: omsg(order, "elis 收撤单", "已吸收 task.status(canceled)，任务置 canceled，停止履约"),
        C: omsg(order, "grace 收撤单", "已吸收 task.status(canceled)，任务置 canceled，取消登记"),
    })
    for a in (B, C):
        d.run(a, "inbox")
        got = [t for t in d.run(a, "tasks") if t["contextId"] == ctx][0]
        item("%s 任务" % SHORT[a], "%s state=%s" % (got["id"], got["status"]["state"]))
    d.step("A 把订单资源标记为 cancelled（本地 data.order 资源）", actors=(A,),
           msg=omsg(order, "frand 订单关闭", "data.order 已置 status=cancelled，三方任务双向 canceled"))
    r = d.run(A, "md", "get", "data.order", key)["resource"]
    d.run(A, "md", "update", "data.order", key, "--if-match", r["etag"],
          "--patch", '{"status":"cancelled"}')
    item("A 的订单", "status=%s" % d.run(A, "md", "get", "data.order", key)["resource"]["value"]["status"])


def phase_settle(d: Demo) -> None:
    banner("幕 7 · 结算：三方协议状态 + A 的订单台账")
    for a in (A, B, C):
        s = d.run(a, "status")
        item(SHORT[a] + " status", "messages=%s ｜ tasks=%s ｜ metadata=%d ｜ peers=%d ｜ mailbox=%s" % (
            s["messages"], s["tasks"], s["metadata"], s["peers"], s["mailbox"]))

    note("\n   A 的订单台账（data.order）：")
    for r in d.run(A, "md", "list", "--collection", "data.order")["items"]:
        item(r["key"], "status=%-10s version=%s updatedBy=%s" % (
            r["value"].get("status"), r["version"], r["updatedBy"]))
    note("\n   A 的订单任务（tasks）：")
    for t in d.run(A, "tasks"):
        arts = ",".join(a["name"] for a in t["artifacts"]) or "-"
        item(t["metadata"]["peer"], "%s  %s  state=%s  artifacts=%s" % (
            t["id"], t["contextId"], t["status"]["state"], arts))
    note("\n   演示现场保留在：%s" % d.home)
    note("   手工继续试：./demo/a2a-demo frand tasks   （frand / elis / grace + a2a.py 子命令）")


def main() -> int:
    ap = argparse.ArgumentParser(description="Timus A2A 模拟运营演示（开学季选课教材履约）")
    ap.add_argument("--home", default=str(Path.home() / ".timus-a2a-demo"),
                    help="演示用 HOME（默认 ~/.timus-a2a-demo，与真实 ~/.timus 隔离）")
    ap.add_argument("--no-notify", action="store_true",
                    help="不调用各 Agent 的 agent-im 通知下发（只跑协议）")
    args = ap.parse_args()

    home = Path(args.home).expanduser().resolve()
    if home.exists():
        shutil.rmtree(home)
    home.mkdir(parents=True, exist_ok=True)

    d = Demo(home, notify=not args.no_notify)
    if d.notify_on and not (d.creds.get("base") and d.creds.get("agent_im") and d.creds.get("elis")):
        print("⚠️  未找到完整通知凭证（API_BASE_URL / AGENT_IM_TOKEN / TIMUS_ELIS_NOTIFY_TOKEN），"
              "通知下发将失败但不影响协议演示", file=sys.stderr)

    # 0. 运营策略速览
    banner("模拟运营策略 · 开学季选课教材履约 v1（A=frand 下单 · B=elis 履约 · C=grace 登记）")
    note("""   规则 R1  所有订单 → elis 校验名额并排课（data.order 写回 status / seatCheck / allocations）
   规则 R2  所有订单 → grace 登记待办（在 A 的 data.order_note 上建 / 改 / 删）
   规则 R3  名额已满 → status=waitlisted，grace 登记候补补货待办（P0）
   规则 R4  用户撤单 → A 本地 cancel + 广播 task.status(canceled)，订单置 cancelled
   规则 R5  并发/越权 → 对端写入必须带 ifMatch(etag)；无 ACL 权限直接 forbidden
   规则 R6  幂等 → 同一 messageId 重放只建一单；信封 id 重复投递直接跳过
   约束   A 只能写自己的 a2a.db；发给 B/C 只是原子写它们的 mailbox/inbox 文件""")

    phase_setup(d)
    phase_discover(d)
    phase_config(d)
    s = phase_order_1(d)
    phase_anomaly(d, s)
    phase_order_2(d)
    phase_order_3(d)
    d.flush()          # 幕 6 最后一步（[23]）的动作通知
    phase_settle(d)

    banner("通知下发台账 · 每个动作步骤由动作方 Agent 调用自己的 agent-im（skills/agent-im）")
    if not d.notify_on:
        note("   已用 --no-notify 运行：本次未发送任何 agent-im 通知。")
        return 0
    ok = sum(1 for n in d.notifications if n["ok"])
    for n in d.notifications:
        item("[%02d] %-5s → %-5s" % (n["step"], SHORT[n["agent"]], n["target"]),
             ("✅ %s" % n["id"]) if n["ok"] else ("❌ %s" % n["err"]))
        note("        %s" % n["msg"])
    note("\n   合计：%d 条动作通知（每条都带订单信息，非固定问候），成功 %d 条，失败 %d 条" % (
        len(d.notifications), ok, len(d.notifications) - ok))
    return 0 if ok == len(d.notifications) else 1


if __name__ == "__main__":
    sys.exit(main())
