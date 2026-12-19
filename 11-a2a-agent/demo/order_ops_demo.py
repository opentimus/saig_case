#!/usr/bin/env python3
"""模拟运营演示：校园代跑买饭（Timus A2A Profile 1.0 · P1 mailbox）。

一条命令跑完三个 Agent 的完整 A2A 流程：
    frand 下单 → elis 收单建抢单池 → grace 抢单+到店取餐+配送+凭证回传 → frand 验收结算

    python3 demo/order_ops_demo.py

每个动作步骤（[01]…[N]）开始时，由上一步的动作方 Agent 调用**自己的** agent-im 通知下发：
  frand → notify_agent.py send PMO
  elis  → notify.py send
  grace → notify_agent.py send SALES
通知文案是本次动作对应的订单/业务信息（订单号、下单人、食堂、菜品、金额、取餐号、动作结果），
绝不发送「你好啊」之类的固定问候。

默认使用独立演示 HOME：~/.timus-a2a-demo（不碰真实 ~/.timus/<agent>/a2a.db），
每次运行前自动清空重建；跑完现场保留，可用 ./demo/a2a-demo 手工接着试。
--no-notify 只跑协议，不调用任何 agent-im 通知。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A = "frand-timus-expert"   # 下单人代理 buyer
B = "elis-timus-expert"    # 食堂收单台 fulfiller
C = "grace-timus-expert"   # 代跑骑手 registrar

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
ROLE = {A: "buyer 下单人代理", B: "fulfiller 食堂收单台", C: "registrar 代跑骑手"}

INDEX_KEY = "order.lunch/v1"
W = 80


# --------------------------------------------------------------------- 输出工具

def banner(title: str) -> None:
    print("\n" + "═" * W)
    print(" " + title)
    print("═" * W)


def note(text: str = "") -> None:
    print(text)


def item(label: str, value: str) -> None:
    print("   %-24s %s" % (label + "：", value))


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
        self._pending: list[tuple[int, str, str]] = []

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

    # ---- 预期会失败的命令：返回 stdout JSON（含 error 对象），不中断演示
    def run_error(self, agent: str, *args: str) -> dict:
        env = dict(os.environ, HOME=str(self.home))
        p = subprocess.run([sys.executable, str(SCRIPTS[agent]), *args], env=env,
                           capture_output=True, text=True)
        if p.returncode == 0:
            raise SystemExit("预期失败但成功：%s %s" % (SHORT[agent], " ".join(args)))
        try:
            return json.loads(p.stdout)
        except ValueError:
            raise SystemExit("失败输出非 JSON：%r %r" % (p.stdout[:200], p.stderr[:200]))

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
            print("      内容：%s" % msg)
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
        if len(err) > 160:
            err = err[:157] + "…"
        self.notifications.append({"step": no, "agent": agent, "target": target, "msg": msg,
                                   "ok": False, "id": "", "err": err})
        print("   ⚠️  %s：失败 ｜ %s" % (label, err))
        print("      内容：%s" % msg)

    # ---- 取某 Agent 最近一次 out 方向的某方法响应
    def last_out(self, agent: str, method: str):
        for m in self.run(agent, "messages", "--direction", "out", "--limit", "100", "--full"):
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


# --------------------------------------------------------------------- 业务工具

def menu_text(order: dict) -> str:
    return "+".join("%s×%d" % (m["name"], m["quantity"]) for m in order["menu"])


def make_order(seq: str, customer: str, canteen: str, menu: list, budget: float,
               deadline: str) -> dict:
    return {
        "orderId": "LUNCH-20261219-" + seq,
        "customer": customer,
        "canteen": canteen,
        "menu": menu,
        "budget": budget,
        "deadline": deadline,
        "status": "created",
    }


def order_payload(order: dict) -> str:
    return json.dumps({k: order[k] for k in
                       ("orderId", "customer", "canteen", "menu", "budget", "deadline")},
                      ensure_ascii=False)


def omsg(order: dict, who: str, text: str) -> str:
    """订单信息通知文案：订单号 / 下单人 / 食堂 / 菜品 / 预算 / 截止 + 动作方 + 结果。"""
    return "代跑买饭｜%s｜%s·%s·%s｜预算%.0f元·%s前送达｜%s：%s" % (
        order["orderId"], order["customer"], order["canteen"], menu_text(order),
        order["budget"], order["deadline"], who, text)


def grab_payload(order: dict, grab_id: str, pickup_code: str, delivery_fee: float,
                 claim_deadline: str) -> dict:
    return {
        "grabId": grab_id,
        "orderId": order["orderId"],
        "state": "open",
        "claimDeadline": claim_deadline,
        "deliveryFee": delivery_fee,
        "pickupCode": pickup_code,
        "canteen": order["canteen"],
        "customer": order["customer"],
        "menu": order["menu"],
    }


# --------------------------------------------------------------------- 演示脚本

def phase_setup(d: Demo) -> None:
    banner("幕 0 · 开场：三个 Agent 各自初始化自己的数据库 / 消息通道 / 元数据")
    d.step("三个 Agent 各自 init 自己的 a2a.db / mailbox / 元数据", actors=(A, B, C), msg={
        A: "代跑买饭上线准备｜frand（下单人代理）初始化完成：a2a.db + mailbox 就绪，待创建 3 笔午餐订单（正常/售罄改单/撤单）",
        B: "代跑买饭上线准备｜elis（食堂收单台）初始化完成：a2a.db + mailbox 就绪，待校验预算与截止时间并开放抢单池",
        C: "代跑买饭上线准备｜grace（代跑骑手）初始化完成：a2a.db + mailbox 就绪，待到店取餐、配送与凭证回传",
    })
    for a in (A, B, C):
        r = d.run(a, "init")
        item("%s（%s）" % (SHORT[a], ROLE[a]), "%s → %s" % (r["db"], r["mailbox"]))
    note("\n   说明：a2a.db 与 mailbox 各自独立（700/600）；既有 tasks.db 完全不动。")


def phase_discover(d: Demo) -> None:
    banner("幕 1 · 发现与握手：frand 找到 elis / grace，拿到 Card、配置与权限")
    d.step("frand 读注册表发现 Agent（a2a.py list）", actors=(A,),
           msg="代跑买饭｜frand 读注册表：发现 elis（食堂收单台）、grace（代跑骑手），确认下单与派单通道")

    for x in d.run(A, "list")["agents"]:
        item(x["agentId"], "%s  ｜  channel=%s" % (x["roleName"], x["channel"]["address"]))

    d.step("frand 向 elis、grace 发起握手（agent.handshake：一次拿 Card + config + channel + permissions）",
           actors=(A,),
           msg="代跑买饭｜frand 向 elis、grace 发起 A2A 握手：取回收单台与骑手的 Card、配置、消息通道与权限")
    for peer in (B, C):
        d.run(A, "handshake", peer)
        item("handshake → %s" % SHORT[peer], "queued（信封写入对方 mailbox/inbox）")

    d.step("elis、grace 各自 inbox：处理握手请求并自动回响应", actors=(B, C), msg={
        B: "代跑买饭｜elis 应答 frand 握手：返回食堂收单台 Card、grab.schema 配置与权限（可接单）",
        C: "代跑买饭｜grace 应答 frand 握手：返回代跑骑手 Card、run.schema 配置与权限（可抢单）",
    })
    for a in (B, C):
        r = d.run(a, "inbox")
        item("%s inbox" % SHORT[a], "处理 %d 封（%s）" % (
            r["count"], ",".join(h.get("method", "?") for h in r["handled"])))

    d.step("frand inbox：吸收 elis / grace 握手响应 → 记入 peers（Card / 初始化配置 / 权限）", actors=(A,),
           msg="代跑买饭｜frand 握手完成：peers=[elis（收单台）, grace（骑手）]，可发起午餐下单")
    r = d.run(A, "inbox")
    item("frand inbox", "吸收 %d 封响应" % r["count"])
    for p in d.run(A, "peers"):
        item("peers.%s" % SHORT[p["agentId"]],
             "config=%s ｜ collections=%s" % (
                 p["configKeys"], list(p["permissions"]["collections"].keys())))


def phase_config(d: Demo) -> None:
    banner("幕 2 · 运营配置：frand 写午餐订单路由索引")
    d.step("frand 配置路由索引 index/%s（谁接单、谁抢单）" % INDEX_KEY, actors=(A,),
           msg="代跑买饭｜frand 配置路由索引 %s：午餐订单 → elis 食堂收单台校验接单 → grace 骑手抢单履约" % INDEX_KEY)
    d.run(A, "md", "create", "index", INDEX_KEY, "--value", json.dumps({
        "targets": [
            {"agent": B, "role": "fulfiller", "purpose": "校验预算与截止时间、确认接单、生成取餐号并开放抢单池"},
            {"agent": C, "role": "registrar", "purpose": "抢单、到店取餐、配送、上传小票与送达凭证"},
        ],
        "payloadRef": "data.order",
    }, ensure_ascii=False))
    item("index/%s" % INDEX_KEY, "version=1（targets=elis,grace；payloadRef=data.order）")


def phase_order_1(d: Demo) -> dict:
    banner("幕 3 · 订单 1（正常链路）：frand 下单 → elis 收单开池 → grace 抢单履约 → frand 验收结算")
    order = make_order(
        "0001", "张三", "一食堂",
        [{"name": "香辣鸡腿饭", "quantity": 1, "price": 18},
         {"name": "冰豆浆", "quantity": 1, "price": 4}],
        28.0, "12:20")
    key, ctx = order["orderId"], "ctx_" + order["orderId"]

    # 1. frand 建单
    d.step("frand 创建午餐订单 data.order/%s（菜品、预算 28 元、12:20 截止）" % key, actors=(A,),
           msg=omsg(order, "frand 下单", "data.order 已创建（created），待推送 elis 收单台"))
    d.run(A, "md", "create", "data.order", key, "--value", json.dumps(order, ensure_ascii=False))
    item("data.order/%s" % key, "status=created ｜ %s·%s" % (order["customer"], menu_text(order)))

    # 2. frand 推给 elis
    d.step("frand 按索引把订单推送到 elis 收单台（message.send，contextId=%s）" % ctx, actors=(A,),
           msg=omsg(order, "frand 推送订单", "已通过 message.send 推送到 elis 收单台，等待校验接单"))
    d.run(A, "send", B, "--context", ctx, "--text", "代跑买饭订单 %s：请收单校验并开放抢单" % key,
          "--data", order_payload(order),
          "--metadata", json.dumps({"targetRole": "fulfiller", "payloadRef": "data.order/" + key},
                                   ensure_ascii=False))
    item("message.send → elis", "queued（信封写入 elis mailbox/inbox）")

    # 3. elis 收单
    d.step("elis inbox 收单建 Task（submitted），并向 frand 回响应", actors=(B,),
           msg=omsg(order, "elis 收单", "已收单建 Task（submitted），开始校验预算与截止时间"))
    d.run(B, "inbox")
    bt = [t for t in d.run(B, "tasks") if t["contextId"] == ctx][0]
    item("elis 建单", "taskId=%s  state=%s" % (bt["id"], bt["status"]["state"]))

    # 4. frand 收响应
    d.step("frand inbox：吸收 elis 响应，拿到 taskId", actors=(A,),
           msg=omsg(order, "frand 收单回执", "已收到 elis 接单响应，拿到 elis 侧 taskId"))
    d.run(A, "inbox")
    at = [t for t in d.run(A, "tasks") if t["contextId"] == ctx][0]
    item("frand 侧任务", "%s ↔ elis  state=%s" % (at["id"], at["status"]["state"]))

    env = d.archive_envelope(B, method="message.send", kind="request")
    d.step("查看一封真实落地信封（elis 收到的 message.send；只读落盘文件）")
    note(json.dumps(env, ensure_ascii=False, indent=2))

    # 5. elis 反向读订单
    d.step("elis 过协议 metadata.get 读取 frand 的订单与 etag（不是读 frand 的库）", actors=(B, A), msg={
        B: omsg(order, "elis 查单", "已通过协议读取订单与 etag，开始校验预算 28 元、12:20 截止时间"),
        A: omsg(order, "frand 响应查单", "已应答 elis 的 metadata.get，返回订单资源与 etag"),
    })
    d.run(B, "md", "get", "data.order", key, "--agent", A)
    d.run(A, "inbox")
    d.run(B, "inbox")
    got = d.last_out(B, "metadata.get")["response"]["result"]["resource"]
    etag1 = got["etag"]
    item("elis 读到", "orderId=%s  budget=%.0f  deadline=%s  version=%s" % (
        got["value"]["orderId"], got["value"]["budget"], got["value"]["deadline"], got["version"]))

    # 6. elis 回写 accepted
    d.step("elis 校验通过，带 etag 回写订单 status=accepted", actors=(B, A), msg={
        B: omsg(order, "elis 确认接单", "预算与截止时间校验通过，回写 status=accepted"),
        A: omsg(order, "frand 收接单回执", "elis 已回写 status=accepted，订单进入待抢单"),
    })
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", etag1,
          "--patch", json.dumps({"status": "accepted", "acceptedBy": B}, ensure_ascii=False))
    d.run(A, "inbox")
    d.run(B, "inbox")
    r = d.run(A, "md", "get", "data.order", key)["resource"]
    etag2 = r["etag"]
    item("frand 的订单", "status=%s  version=%s  updatedBy=%s" % (
        r["value"]["status"], r["version"], r["updatedBy"]))

    # 7. elis 建抢单池
    grab_id = "GRAB-20261219-0001"
    pickup = "PICK-018"
    grab = grab_payload(order, grab_id, pickup, 5.0, "12:05")
    d.step("elis 创建抢单任务 data.grab/%s（state=open，取餐号 %s，配送费 5 元，12:05 抢单截止）" % (grab_id, pickup),
           actors=(B,),
           msg=omsg(order, "elis 开放抢单池", "已创建 %s，取餐号 %s，配送费 5 元，12:05 抢单截止，推送给 grace 骑手" % (grab_id, pickup)))
    d.run(B, "md", "create", "data.grab", grab_id, "--value", json.dumps(grab, ensure_ascii=False))
    item("data.grab/%s" % grab_id, "state=open ｜ pickupCode=%s ｜ deliveryFee=5" % pickup)

    # 8. elis 通知 grace
    d.step("elis 把抢单任务推送给 grace 骑手（message.send，同一 contextId）", actors=(B,),
           msg=omsg(order, "elis 派单给骑手", "已把 %s（取餐号 %s，配送费 5 元）推送到 grace 消息通道" % (grab_id, pickup)))
    d.run(B, "send", C, "--context", ctx,
          "--text", "代跑买饭抢单 %s：%s %s，取餐号 %s，配送费 5 元" % (
              grab_id, order["canteen"], menu_text(order), pickup),
          "--data", json.dumps({"grabId": grab_id, "orderId": key, "pickupCode": pickup,
                                "deliveryFee": 5.0}, ensure_ascii=False),
          "--metadata", json.dumps({"targetRole": "registrar", "payloadRef": "data.grab/" + grab_id},
                                   ensure_ascii=False))
    item("message.send → grace", "queued（信封写入 grace mailbox/inbox）")

    # 9. grace 收单
    d.step("grace inbox 收单建 Task（submitted），并回响应给 elis", actors=(C,),
           msg=omsg(order, "grace 收到抢单通知", "已收到 %s 抢单任务，准备 reading data.grab 并抢占" % grab_id))
    d.run(C, "inbox")
    ct = [t for t in d.run(C, "tasks") if t["contextId"] == ctx][0]
    item("grace 建单", "taskId=%s  state=%s" % (ct["id"], ct["status"]["state"]))

    # 10. elis 收 grace 响应
    d.step("elis inbox：吸收 grace 响应，拿到 grace 侧 taskId", actors=(B,),
           msg=omsg(order, "elis 收骑手回执", "已收到 grace 对 %s 的抢单响应，等待其抢占" % grab_id))
    d.run(B, "inbox")
    item("elis 收响应", "grace 已确认收到抢单任务")

    # 11. grace 读取抢单任务
    d.step("grace 过协议 metadata.get 读取 elis 的 data.grab/%s 与 etag" % grab_id, actors=(C, B), msg={
        C: omsg(order, "grace 查看抢单池", "已通过协议读取 %s 与 etag，state=open，准备抢单" % grab_id),
        B: omsg(order, "elis 响应查池", "已应答 grace 的 metadata.get，返回 %s 与 etag" % grab_id),
    })
    d.run(C, "md", "get", "data.grab", grab_id, "--agent", B)
    d.run(B, "inbox")
    d.run(C, "inbox")
    gr = d.last_out(C, "metadata.get")["response"]["result"]["resource"]
    grab_etag = gr["etag"]
    item("grace 读到", "grabId=%s  state=%s  pickupCode=%s  deliveryFee=%.0f" % (
        gr["value"]["grabId"], gr["value"]["state"], gr["value"]["pickupCode"], gr["value"]["deliveryFee"]))

    # 12. grace 抢单
    d.step("grace 带 etag 抢占 data.grab/%s：state=claimed，claimSeq=1，claimedBy=grace" % grab_id,
           actors=(C, B), msg={
        C: omsg(order, "grace 抢单成功", "claimSeq=1，%s（取餐号 %s）已抢占，前往%s取餐" % (grab_id, pickup, order["canteen"])),
        B: omsg(order, "elis 确认被抢", "%s 已被 grace 抢占（claimSeq=1），取餐号 %s 生效" % (grab_id, pickup)),
    })
    d.run(C, "md", "update", "data.grab", grab_id, "--agent", B, "--if-match", grab_etag,
          "--patch", json.dumps({"state": "claimed", "claimedBy": C, "claimSeq": 1,
                                 "claimedAt": "2026-12-19 11:42:03"}, ensure_ascii=False))
    d.run(B, "inbox")
    d.run(C, "inbox")
    gr2 = d.run(B, "md", "get", "data.grab", grab_id)["resource"]
    grab_etag2 = gr2["etag"]
    item("elis 抢单池", "state=%s  claimedBy=%s  claimSeq=%s" % (
        gr2["value"]["state"], SHORT.get(gr2["value"]["claimedBy"], gr2["value"]["claimedBy"]),
        gr2["value"]["claimSeq"]))

    # 13. elis 回写订单 claimed
    d.step("elis 回写 frand 订单 status=claimed（带新 etag）", actors=(B, A), msg={
        B: omsg(order, "elis 更新订单", "订单 status 已回写 claimed，骑手 grace 已接单"),
        A: omsg(order, "frand 收抢单回执", "订单 status=claimed，骑手 grace 已抢单，预计 12:10 送达"),
    })
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", etag2,
          "--patch", json.dumps({"status": "claimed", "runner": C, "eta": "12:10"},
                                ensure_ascii=False))
    d.run(A, "inbox")
    d.run(B, "inbox")
    r = d.run(A, "md", "get", "data.order", key)["resource"]
    etag3 = r["etag"]
    item("frand 的订单", "status=%s  runner=%s  eta=%s" % (
        r["value"]["status"], SHORT[r["value"]["runner"]], r["value"]["eta"]))

    # 14. grace 本地建履约
    run_id = "RUN-20261219-0001"
    fulfill = {
        "fulfillmentId": run_id,
        "orderId": key,
        "runner": C,
        "state": "claimed",
        "pickupCode": pickup,
        "eta": "12:10",
    }
    d.step("grace 本地创建履约记录 data.fulfillment/%s（state=claimed）" % run_id, actors=(C,),
           msg=omsg(order, "grace 开始履约", "已创建本地履约记录 %s（state=claimed），前往%s取餐（取餐号 %s）" % (
               run_id, order["canteen"], pickup)))
    d.run(C, "md", "create", "data.fulfillment", run_id, "--value", json.dumps(fulfill, ensure_ascii=False))
    item("data.fulfillment/%s" % run_id, "state=claimed ｜ pickupCode=%s ｜ eta=12:10" % pickup)

    # 15. grace 到店取餐 + 配送
    d.step("grace 推进 task：working → 到店取餐 → 配送中（task update 自动回发 task.status 事件）",
           actors=(C,),
           msg=omsg(order, "grace 已取餐配送", "%s 已到%s取餐（取餐号 %s），正在配送，预计 12:10 送达" % (
               run_id, order["canteen"], pickup)))
    d.run(C, "task", "update", ct["id"], "--state", "working",
          "--summary", "已到%s取餐（取餐号 %s），配送中，预计 12:10 送达" % (order["canteen"], pickup))
    # elis 吸收 grace 的 task.status(working)，并把它中继回 frand（elis 的收单任务 bt peer=frand）
    d.run(B, "inbox")
    d.run(B, "task", "update", bt["id"], "--state", "working",
          "--summary", "骑手 grace 已到%s取餐（取餐号 %s），配送中，预计 12:10 送达" % (order["canteen"], pickup))
    r = d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]
    d.run(C, "md", "update", "data.fulfillment", run_id, "--if-match", r["etag"],
          "--patch", json.dumps({"state": "delivering", "canteenPickupAt": "2026-12-19 11:50:12"},
                                ensure_ascii=False))
    item("data.fulfillment/%s" % run_id, "state=delivering ｜ updatedBy=%s" % C)

    # 16. grace 上传凭证
    receipt_no = "RC-20261219-018"
    proof = {
        "fulfillmentId": run_id,
        "orderId": key,
        "runner": C,
        "state": "delivered",
        "pickupCode": pickup,
        "receipt": {"no": receipt_no, "amount": 22.0, "items": menu_text(order)},
        "proof": {
            "receiptImage": "proofs/RC-20261219-018.jpg",
            "handoverPhoto": "proofs/DELIVERY-0001.jpg",
            "signedBy": "张三",
        },
        "deliveredAt": "2026-12-19 12:08:40",
        "eta": "12:10",
    }
    d.step("grace 完成配送，上传小票 %s 与送达凭证，更新 data.fulfillment 为 delivered" % receipt_no,
           actors=(C,),
           msg=omsg(order, "grace 上传凭证", "已送达（12:08:40），小票 %s 金额 22 元，凭证 %s，请 frand 验收" % (
               receipt_no, "proofs/DELIVERY-0001.jpg")))
    r = d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]
    d.run(C, "md", "update", "data.fulfillment", run_id, "--if-match", r["etag"],
          "--value", json.dumps(proof, ensure_ascii=False))
    r = d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]
    run_etag = r["etag"]
    item("data.fulfillment/%s" % run_id, "state=delivered ｜ receipt=%s ｜ amount=22.0" % receipt_no)

    # 17. grace 任务完成
    d.step("grace 把任务置 completed，附制品 proof（小票/送达凭证/送达时间）", actors=(C,),
           msg=omsg(order, "grace 履约完成", "任务 working→completed，制品 proof：小票 %s / 送达 12:08:40 / 代跑费 5 元待结算" % receipt_no))
    d.run(C, "task", "update", ct["id"], "--state", "completed",
          "--summary", "已送达并上传凭证，%s 收 %s 元" % (order["customer"], receipt_no),
          "--artifact", "proof=" + json.dumps({
              "orderId": key, "receiptNo": receipt_no, "amount": 22.0,
              "deliveredAt": "2026-12-19 12:08:40", "deliveryFee": 5.0,
              "proof": "proofs/RC-20261219-018.jpg"}, ensure_ascii=False))
    # elis 吸收 grace 的 task.status(completed)，把履约结果中继回 frand
    d.run(B, "inbox")
    d.run(B, "task", "update", bt["id"], "--state", "completed",
          "--summary", "骑手 grace 已送达并上传凭证：小票 %s 金额 22 元，12:08:40 送达，代跑费 5 元" % receipt_no,
          "--artifact", "delivery=" + json.dumps({
              "orderId": key, "runner": C, "receiptNo": receipt_no, "amount": 22.0,
              "deliveredAt": "2026-12-19 12:08:40", "deliveryFee": 5.0}, ensure_ascii=False))

    # 18. frand 收事件
    d.step("frand inbox：吸收 elis 中继的 task.status（working → completed），读取 delivery 制品", actors=(A,),
           msg=omsg(order, "frand 收履约回执", "已吸收 elis 中继的 task.status working→completed，制品 delivery：骑手 grace 送达 12:08:40，小票 %s" % receipt_no))
    d.run(A, "inbox")
    atask = [t for t in d.run(A, "tasks") if t["contextId"] == ctx][0]
    item("frand 的任务", "state=%s  artifacts=%s" % (
        atask["status"]["state"], ",".join(a["name"] for a in atask["artifacts"]) or "-"))

    # 19. frand 验收
    d.step("frand 过协议读取 grace 的 data.fulfillment/%s 并带 etag 验收，更新订单 status=completed" % run_id,
           actors=(A, C), msg={
        A: omsg(order, "frand 验收通过", "已从 grace 读取 data.fulfillment：小票 %s 金额 22 元、送达 12:08:40，验收通过，订单置 completed" % receipt_no),
        C: omsg(order, "grace 收验收回执", "已应答 frand 对 %s 的 metadata.get，订单已验收完成" % run_id),
    })
    d.run(A, "md", "get", "data.fulfillment", run_id, "--agent", C)
    d.run(C, "inbox")
    d.run(A, "inbox")
    fr = d.last_out(A, "metadata.get")["response"]["result"]["resource"]
    item("frand 读到履约", "state=%s  receipt=%s  deliveredAt=%s" % (
        fr["value"]["state"], fr["value"]["receipt"]["no"], fr["value"]["deliveredAt"]))
    d.run(A, "md", "update", "data.order", key, "--if-match", etag3,
          "--patch", json.dumps({"status": "completed", "proof": {
              "receiptNo": receipt_no, "amount": 22.0, "deliveredAt": "2026-12-19 12:08:40",
              "deliveryFee": 5.0}}, ensure_ascii=False))
    ro = d.run(A, "md", "get", "data.order", key)["resource"]
    item("frand 订单结算", "status=%s  version=%s  receipt=%s  代跑费=5 元" % (
        ro["value"]["status"], ro["version"], ro["value"]["proof"]["receiptNo"]))
    return {"order": order, "key": key, "ctx": ctx, "etag3": etag3, "bt": bt["id"],
            "ct": ct["id"], "grab_id": grab_id, "grab_etag2": grab_etag2, "run_id": run_id,
            "run_etag": run_etag}


def phase_anomaly(d: Demo, s: dict) -> None:
    banner("幕 4 · 异常与风控：越权拒绝 / 过期 etag 抢单冲突重试 / 同 messageId 幂等重放")
    key = s["key"]

    d.step("grace 想直接改 frand 的 data.order → ACL 拒绝（forbidden）", actors=(C, A), msg={
        C: omsg(s["order"], "grace 越权被拒", "尝试直接改 frand/data.order 被 ACL 拒绝（forbidden），未改动订单"),
        A: omsg(s["order"], "frand 拦截越权", "已拒绝 grace 对 data.order 的越权写请求（forbidden），订单仍为 completed"),
    })
    d.run(C, "md", "update", "data.order", key, "--agent", A, "--patch", '{"budget":999}')
    d.run(A, "inbox")
    d.run(C, "inbox")
    err = d.last_out(C, "metadata.update")["error"]
    item("grace 被拒", "%s ｜ %s ｜ details=%s" % (err["code"], err["message"], err.get("details")))

    d.step("elis 用过期 etag 尝试修改抢单池状态 → etag_mismatch，回带 currentEtag，按新 etag 重试成功",
           actors=(B, A), msg={
        B: omsg(s["order"], "elis 冲突重试", "过期 etag 更新 %s 被拒（etag_mismatch），按 currentEtag 重试成功，写入审计字段" % s["grab_id"]),
        A: omsg(s["order"], "frand 记录冲突处理", "elis 完成 etag 冲突重试：%s version 递增，订单数据未受影响" % s["grab_id"]),
    })
    err = d.run_error(B, "md", "update", "data.grab", s["grab_id"],
                      "--if-match", 'W/"stale-etag-000000"', "--patch", '{"audit":"closed"}')["error"]
    item("冲突返回", "%s ｜ details=%s" % (err["code"], err.get("details")))
    fresh = err["details"]["currentEtag"]
    d.run(B, "md", "update", "data.grab", s["grab_id"], "--if-match", fresh,
          "--patch", '{"audit":"closed","closedBy":%s}' % json.dumps(B))
    g = d.run(B, "md", "get", "data.grab", s["grab_id"])["resource"]
    item("重试成功", "version=%s  state=%s  audit=%s" % (
        g["version"], g["value"]["state"], g["value"].get("audit")))

    d.step("幂等：同一 messageId 重放两次 message.send → elis 只建一个任务", actors=(A, B), msg={
        A: "代跑买饭｜幂等重放测试｜frand 同一 messageId 连发两次 message.send（ctx_LUNCH_IDEMPOTENT_DEMO）",
        B: "代跑买饭｜幂等重放测试｜elis 收到两次重复投递：同一 messageId 只建一个任务，未重复开抢单池",
    })
    params = json.dumps({"message": {
        "messageId": "msg_LUNCH_IDEMPOTENT_DEMO_0001",
        "contextId": "ctx_LUNCH_IDEMPOTENT_DEMO",
        "role": "user",
        "parts": [{"text": "代跑买饭｜幂等重放：LUNCH-20261219-0001 状态查询"}]}}, ensure_ascii=False)
    for i in (1, 2):
        d.run(A, "call", B, "message.send", "--params", params)
        d.run(B, "inbox")
        d.run(A, "inbox")
    n = sum(1 for t in d.run(B, "tasks") if t["contextId"] == "ctx_LUNCH_IDEMPOTENT_DEMO")
    item("elis 侧任务数", "%d（重放未重复建单）" % n)


def phase_order_2(d: Demo) -> None:
    banner("幕 5 · 订单 2（售罄改单）：grace 抢单后发现售罄 → input-required → frand 改单 → 继续履约")
    order = make_order(
        "0002", "李四", "二食堂",
        [{"name": "番茄牛腩面", "quantity": 1, "price": 20}],
        24.0, "12:30")
    key, ctx = order["orderId"], "ctx_" + order["orderId"]
    grab_id = "GRAB-20261219-0002"
    run_id = "RUN-20261219-0002"
    pickup = "PICK-026"

    d.step("frand 建订单 data.order/%s 并推送给 elis 收单台（李四·二食堂番茄牛腩面×1，预算 24 元，12:30）" % key,
           actors=(A,),
           msg=omsg(order, "frand 下单", "已创建 data.order 并推送到 elis 收单台，等待校验接单"))
    d.run(A, "md", "create", "data.order", key, "--value", json.dumps(order, ensure_ascii=False))
    d.run(A, "send", B, "--context", ctx, "--text", "代跑买饭订单 %s：请收单" % key,
          "--data", order_payload(order),
          "--metadata", json.dumps({"targetRole": "fulfiller", "payloadRef": "data.order/" + key},
                                   ensure_ascii=False))

    d.step("elis 收单建 Task，读取订单，校验通过后回写 accepted、开抢单池并推给 grace",
           actors=(B,), msg={
        B: omsg(order, "elis 确认接单", "校验通过，订单置 accepted；已创建 %s（取餐号 %s，配送费 5 元），推送给 grace" % (grab_id, pickup))
    })
    d.run(B, "inbox")
    bt = [t for t in d.run(B, "tasks") if t["contextId"] == ctx][0]
    d.run(A, "inbox")
    d.run(B, "md", "get", "data.order", key, "--agent", A)
    d.run(A, "inbox")
    d.run(B, "inbox")
    et1 = d.last_out(B, "metadata.get")["response"]["result"]["resource"]["etag"]
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", et1,
          "--patch", '{"status":"accepted"}')
    d.run(A, "inbox")
    d.run(B, "inbox")
    order_etag = d.run(A, "md", "get", "data.order", key)["resource"]["etag"]
    d.run(B, "md", "create", "data.grab", grab_id, "--value", json.dumps(
        grab_payload(order, grab_id, pickup, 5.0, "12:15"), ensure_ascii=False))
    d.run(B, "send", C, "--context", ctx,
          "--text", "代跑买饭抢单 %s：%s %s，取餐号 %s" % (grab_id, order["canteen"], menu_text(order), pickup),
          "--data", json.dumps({"grabId": grab_id, "orderId": key, "pickupCode": pickup,
                                "deliveryFee": 5.0}, ensure_ascii=False),
          "--metadata", json.dumps({"targetRole": "registrar", "payloadRef": "data.grab/" + grab_id},
                                   ensure_ascii=False))
    item("订单 2 已开放", "%s ｜ %s ｜ pickupCode=%s" % (key, grab_id, pickup))

    d.step("grace 收单、读取抢单池并抢占成功", actors=(C, B), msg={
        C: omsg(order, "grace 抢单成功", "已抢占 %s（claimSeq=1），前往%s取餐" % (grab_id, order["canteen"])),
        B: omsg(order, "elis 确认被抢", "%s 已被 grace 抢占，等待取餐回执" % grab_id),
    })
    d.run(C, "inbox")
    ct = [t for t in d.run(C, "tasks") if t["contextId"] == ctx][0]
    d.run(B, "inbox")
    d.run(C, "md", "get", "data.grab", grab_id, "--agent", B)
    d.run(B, "inbox")
    d.run(C, "inbox")
    ge = d.last_out(C, "metadata.get")["response"]["result"]["resource"]["etag"]
    d.run(C, "md", "update", "data.grab", grab_id, "--agent", B, "--if-match", ge,
          "--patch", json.dumps({"state": "claimed", "claimedBy": C, "claimSeq": 1},
                                ensure_ascii=False))
    d.run(B, "inbox")
    d.run(C, "inbox")
    d.run(C, "md", "create", "data.fulfillment", run_id, "--value", json.dumps({
        "fulfillmentId": run_id, "orderId": key, "runner": C, "state": "claimed",
        "pickupCode": pickup, "eta": "12:24"}, ensure_ascii=False))
    item("grace 已抢单", "taskId=%s  grab=%s  fulfillment=%s" % (ct["id"], grab_id, run_id))

    d.step("grace 到店发现番茄牛腩面售罄：更新履约 state=sold_out，任务置 input-required 并回发事件",
           actors=(C, B, A), msg={
        C: omsg(order, "grace 发现售罄", "到%s发现番茄牛腩面售罄，履约 %s 置 sold_out，任务置 input-required，请 frand 决定改单或撤单" % (order["canteen"], run_id)),
        B: omsg(order, "elis 关注售罄", "%s 对应订单 %s 出现售罄，骑手已发起 input-required，等待下单人决定" % (grab_id, key)),
        A: omsg(order, "frand 收到售罄事件", "已吸收 grace 的 input-required/sold_out 事件，等待用户选择替换菜品或撤单"),
    })
    r = d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]
    d.run(C, "md", "update", "data.fulfillment", run_id, "--if-match", r["etag"],
          "--patch", '{"state":"sold_out","soldOutItem":"番茄牛腩面"}')
    d.run(C, "task", "update", ct["id"], "--state", "input-required",
          "--summary", "二食堂番茄牛腩面售罄，建议改单为香菇滑鸡饭（差价 0 元），等待下单人确认",
          "--artifact", 'soldOut={"orderId":"%s","item":"番茄牛腩面","suggestion":"香菇滑鸡饭","priceDelta":0}' % key)
    d.run(B, "inbox")
    # elis 把 grace 的 input-required 中继回 frand（elis 收单任务 bt 的 peer 是 frand）
    d.run(B, "task", "update", bt["id"], "--state", "input-required",
          "--summary", "骑手 grace 到二食堂发现番茄牛腩面售罄，等待下单人选择改单或撤单",
          "--artifact", 'soldOut={"orderId":"%s","item":"番茄牛腩面","suggestion":"香菇滑鸡饭","priceDelta":0}' % key)
    d.run(A, "inbox")
    item("grace 任务", "state=%s  fulfillment=%s" % (
        d.run(C, "task", "get", ct["id"])["status"]["state"], "sold_out"))

    d.step("frand 吸收售罄事件，确认用户选择：改单为香菇滑鸡饭（差价 0 元），更新订单并重发改单消息给 elis 与 grace",
           actors=(A,), msg=omsg(order, "frand 确认改单", "用户选择替换为香菇滑鸡饭×1（差价 0 元，仍在 24 元预算内），订单置 change-proposed 并通知 elis、grace"))
    r = d.run(A, "md", "get", "data.order", key)["resource"]
    d.run(A, "md", "update", "data.order", key, "--if-match", r["etag"],
          "--patch", json.dumps({
              "status": "change-proposed",
              "changeRequest": {"from": "番茄牛腩面", "to": "香菇滑鸡饭", "priceDelta": 0,
                                "requestedBy": "李四", "confirmed": True},
          }, ensure_ascii=False))
    # 重新发送一条改单消息（当前协议 send --task 不会续接原任务；用同 contextId 新消息驱动双方响应）
    change = {"orderId": key, "grabId": grab_id, "fulfillmentId": run_id,
              "change": {"from": "番茄牛腩面", "to": "香菇滑鸡饭", "priceDelta": 0}}
    for peer, role, ref in ((B, "fulfiller", "data.grab/" + grab_id),
                            (C, "registrar", "data.fulfillment/" + run_id)):
        d.run(A, "send", peer, "--context", ctx,
              "--text", "改单确认 %s：番茄牛腩面售罄，替换为香菇滑鸡饭×1（差价 0 元）" % key,
              "--data", json.dumps(change, ensure_ascii=False),
              "--metadata", json.dumps({"messageType": "order.change", "targetRole": role,
                                        "payloadRef": ref}, ensure_ascii=False))
    item("frand 改单", "status=change-proposed ｜ 番茄牛腩面 → 香菇滑鸡饭（差价 0 元）")

    d.step("elis 收改单消息：更新抢单池 data.grab 为改单后备注，并回写订单 status=accepted",
           actors=(B, A), msg={
        B: omsg(order, "elis 确认改单", "已更新 %s：替换菜品 香菇滑鸡饭×1（差价 0 元），取餐号 %s 继续有效" % (grab_id, pickup)),
        A: omsg(order, "frand 收改单回执", "elis 已确认改单，订单回到 accepted，等待 grace 继续履约"),
    })
    d.run(B, "inbox")
    g = d.run(B, "md", "get", "data.grab", grab_id)["resource"]
    d.run(B, "md", "update", "data.grab", grab_id, "--if-match", g["etag"],
          "--patch", json.dumps({"replacement": "香菇滑鸡饭", "priceDelta": 0,
                                 "state": "open", "claimedBy": None, "claimSeq": None}, ensure_ascii=False))
    o = d.run(A, "md", "get", "data.order", key)["resource"]
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", o["etag"],
          "--patch", json.dumps({"status": "accepted", "canteen": "二食堂",
                                 "menu": [{"name": "香菇滑鸡饭", "quantity": 1, "price": 20}],
                                 "budget": 24.0, "deadline": "12:30"}, ensure_ascii=False))
    d.run(A, "inbox")
    d.run(B, "inbox")
    item("elis 改单完成", "grab=%s state=open ｜ replacement=香菇滑鸡饭" % grab_id)

    d.step("grace 收改单消息：重新抢占 data.grab → 恢复履约状态，原任务 input-required → working → completed，回传新小票与凭证",
           actors=(C, B), msg={
        C: omsg(order, "grace 改单后履约完成", "已重新抢占 %s（claimSeq=2），取香菇滑鸡饭×1（取餐号 %s），小票 RC-20261219-026 金额 20 元，12:22:15 送达，任务 completed" % (grab_id, pickup)),
        B: omsg(order, "elis 确认改单履约", "%s 已由 grace 重新抢占（claimSeq=2）并送达香菇滑鸡饭，抢单池置 completed" % grab_id),
    })
    d.run(C, "inbox")
    d.run(C, "md", "get", "data.grab", grab_id, "--agent", B)
    d.run(B, "inbox")
    d.run(C, "inbox")
    g = d.last_out(C, "metadata.get")["response"]["result"]["resource"]
    d.run(C, "md", "update", "data.grab", grab_id, "--agent", B, "--if-match", g["etag"],
          "--patch", json.dumps({"state": "claimed", "claimedBy": C, "claimSeq": 2},
                                ensure_ascii=False))
    d.run(B, "inbox")
    d.run(C, "inbox")
    r = d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]
    d.run(C, "md", "update", "data.fulfillment", run_id, "--if-match", r["etag"],
          "--patch", json.dumps({
              "state": "delivered", "menu": [{"name": "香菇滑鸡饭", "quantity": 1, "price": 20}],
              "receipt": {"no": "RC-20261219-026", "amount": 20.0},
              "deliveredAt": "2026-12-19 12:22:15",
              "proof": {"receiptImage": "proofs/RC-20261219-026.jpg",
                        "handoverPhoto": "proofs/DELIVERY-0002.jpg"},
          }, ensure_ascii=False))
    d.run(C, "task", "update", ct["id"], "--state", "working", "--summary", "已确认改单为香菇滑鸡饭，取餐号 %s，配送中" % pickup)
    d.run(C, "task", "update", ct["id"], "--state", "completed", "--summary", "已送达香菇滑鸡饭，小票 RC-20261219-026",
          "--artifact", 'proof={"orderId":"%s","receiptNo":"RC-20261219-026","amount":20.0,"deliveredAt":"2026-12-19 12:22:15"}' % key)
    d.run(C, "md", "get", "data.grab", grab_id, "--agent", B)
    d.run(B, "inbox")
    d.run(C, "inbox")
    g = d.last_out(C, "metadata.get")["response"]["result"]["resource"]
    d.run(C, "md", "update", "data.grab", grab_id, "--agent", B, "--if-match", g["etag"],
          "--patch", '{"state":"completed"}')
    d.run(B, "inbox")
    d.run(C, "inbox")
    item("elis 抢单池", "grab=%s state=%s claimSeq=%s" % (
        grab_id, d.run(B, "md", "get", "data.grab", grab_id)["resource"]["value"]["state"], 2))
    # elis 把改单后的履约完成中继回 frand
    d.run(B, "inbox")
    d.run(B, "task", "update", bt["id"], "--state", "completed",
          "--summary", "骑手 grace 已送达改单后的香菇滑鸡饭×1，小票 RC-20261219-026 金额 20 元，12:22:15 送达",
          "--artifact", "delivery=" + json.dumps({
              "orderId": key, "runner": C, "receiptNo": "RC-20261219-026", "amount": 20.0,
              "deliveredAt": "2026-12-19 12:22:15", "deliveryFee": 5.0}, ensure_ascii=False))

    d.step("frand 收 elis 中继的履约完成事件，验收改单履约并更新订单 completed", actors=(A,), msg={
        A: omsg(order, "frand 验收改单", "已验收香菇滑鸡饭×1（小票 RC-20261219-026，金额 20 元，12:22:15 送达），订单置 completed")
    })
    d.run(A, "inbox")
    o = d.run(A, "md", "get", "data.order", key)["resource"]
    d.run(A, "md", "update", "data.order", key, "--if-match", o["etag"],
          "--patch", json.dumps({"status": "completed", "proof": {
              "receiptNo": "RC-20261219-026", "amount": 20.0,
              "deliveredAt": "2026-12-19 12:22:15"}}, ensure_ascii=False))
    ro = d.run(A, "md", "get", "data.order", key)["resource"]
    item("订单 2 结算", "status=%s  menu=%s  receipt=%s" % (
        ro["value"]["status"], ro["value"]["menu"][0]["name"], ro["value"]["proof"]["receiptNo"]))


def phase_order_3(d: Demo) -> None:
    banner("幕 6 · 订单 3（撤单）：frand 取消 → elis 关闭抢单池 → grace 取消履约，三方状态闭环")
    order = make_order(
        "0003", "王五", "三食堂",
        [{"name": "麻辣香锅", "quantity": 1, "price": 30}],
        35.0, "12:40")
    key, ctx = order["orderId"], "ctx_" + order["orderId"]
    grab_id = "GRAB-20261219-0003"
    run_id = "RUN-20261219-0003"

    d.step("frand 建订单并推送 elis；elis 收单建 Task、回写 accepted、开放抢单池并推给 grace",
           actors=(A, B), msg={
        A: omsg(order, "frand 下单", "已创建 data.order 并推送到 elis 收单台"),
        B: omsg(order, "elis 收单开池", "已接单（accepted），创建 %s（取餐号 PICK-033，配送费 5 元）并推送给 grace" % grab_id),
    })
    d.run(A, "md", "create", "data.order", key, "--value", json.dumps(order, ensure_ascii=False))
    d.run(A, "send", B, "--context", ctx, "--text", "代跑买饭订单 %s：请收单" % key,
          "--data", order_payload(order),
          "--metadata", json.dumps({"targetRole": "fulfiller", "payloadRef": "data.order/" + key},
                                   ensure_ascii=False))
    d.run(B, "inbox")
    bt = [t for t in d.run(B, "tasks") if t["contextId"] == ctx][0]
    d.run(A, "inbox")
    d.run(B, "md", "get", "data.order", key, "--agent", A)
    d.run(A, "inbox")
    d.run(B, "inbox")
    et = d.last_out(B, "metadata.get")["response"]["result"]["resource"]["etag"]
    d.run(B, "md", "update", "data.order", key, "--agent", A, "--if-match", et,
          "--patch", '{"status":"accepted"}')
    d.run(A, "inbox")
    d.run(B, "inbox")
    d.run(B, "md", "create", "data.grab", grab_id, "--value", json.dumps(
        grab_payload(order, grab_id, "PICK-033", 5.0, "12:25"), ensure_ascii=False))
    d.run(B, "send", C, "--context", ctx,
          "--text", "代跑买饭抢单 %s：%s %s，取餐号 PICK-033" % (grab_id, order["canteen"], menu_text(order)),
          "--data", json.dumps({"grabId": grab_id, "orderId": key, "pickupCode": "PICK-033"},
                               ensure_ascii=False),
          "--metadata", json.dumps({"targetRole": "registrar", "payloadRef": "data.grab/" + grab_id},
                                   ensure_ascii=False))

    d.step("grace 收单并抢占 %s，创建 data.fulfillment/%s" % (grab_id, run_id), actors=(C, B), msg={
        C: omsg(order, "grace 抢单成功", "已抢占 %s（claimSeq=1），创建履约 %s，等待取餐" % (grab_id, run_id)),
        B: omsg(order, "elis 确认被抢", "%s 已被 grace 抢占，等待骑手取餐" % grab_id),
    })
    d.run(C, "inbox")
    ct = [t for t in d.run(C, "tasks") if t["contextId"] == ctx][0]
    d.run(B, "inbox")
    d.run(C, "md", "get", "data.grab", grab_id, "--agent", B)
    d.run(B, "inbox")
    d.run(C, "inbox")
    ge = d.last_out(C, "metadata.get")["response"]["result"]["resource"]["etag"]
    d.run(C, "md", "update", "data.grab", grab_id, "--agent", B, "--if-match", ge,
          "--patch", json.dumps({"state": "claimed", "claimedBy": C, "claimSeq": 1},
                                ensure_ascii=False))
    d.run(B, "inbox")
    d.run(C, "inbox")
    d.run(C, "md", "create", "data.fulfillment", run_id, "--value", json.dumps({
        "fulfillmentId": run_id, "orderId": key, "runner": C, "state": "claimed",
        "pickupCode": "PICK-033"}, ensure_ascii=False))
    item("订单 3 已在履约中", "taskId=%s  grab=%s  fulfillment=%s" % (ct["id"], grab_id, run_id))

    d.step("frand 收到用户撤单：把订单置 cancelled，并对 elis 的收单 Task 执行 task cancel（广播 task.status(canceled)）",
           actors=(A,), msg=omsg(order, "frand 用户撤单", "已将订单置 cancelled，并对 elis 收单任务执行 task cancel，广播 task.status(canceled)；elis 会同步关闭抢单池并通知 grace"))
    o = d.run(A, "md", "get", "data.order", key)["resource"]
    d.run(A, "md", "update", "data.order", key, "--if-match", o["etag"],
          "--patch", json.dumps({"status": "cancelled", "cancelReason": "用户临时有事"}, ensure_ascii=False))
    at = [t for t in d.run(A, "tasks") if t["contextId"] == ctx][0]
    d.run(A, "task", "cancel", at["id"])
    item("frand 撤单", "order=%s ｜ elis task=canceled（事件已入 elis mailbox/inbox）" % d.run(A, "md", "get", "data.order", key)["resource"]["value"]["status"])

    d.step("elis 吸收 canceled 事件与撤单消息：把 data.grab/%s 置 cancelled" % grab_id,
           actors=(B, A, C), msg={
        B: omsg(order, "elis 关闭抢单池", "已吸收取消事件，%s 置 cancelled，停止该单取餐" % grab_id),
        A: omsg(order, "frand 确认撤单闭环", "elis 已关闭抢单池并回执，订单与抢单池状态一致"),
        C: omsg(order, "grace 收到撤单", "已收到撤单通知，准备取消履约 %s" % run_id),
    })
    d.run(B, "inbox")
    g = d.run(B, "md", "get", "data.grab", grab_id)["resource"]
    d.run(B, "md", "update", "data.grab", grab_id, "--if-match", g["etag"],
          "--patch", json.dumps({"state": "cancelled", "cancelReason": "用户撤单"}, ensure_ascii=False))
    # elis 用一条消息告知 grace 撤单结果
    d.run(B, "send", C, "--context", ctx, "--text", "elis 撤单确认 %s：抢单池已关闭" % grab_id,
          "--data", json.dumps({"grabId": grab_id, "orderId": key, "state": "cancelled"},
                               ensure_ascii=False),
          "--metadata", json.dumps({"messageType": "order.cancel", "targetRole": "registrar",
                                    "payloadRef": "data.grab/" + grab_id}, ensure_ascii=False))
    item("elis 抢单池", "grab=%s ｜ state=cancelled" % grab_id)

    d.step("grace 吸收撤单通知：更新 data.fulfillment/%s 为 canceled，原任务置 canceled" % run_id,
           actors=(C,), msg=omsg(order, "grace 取消履约", "已停止取餐配送，履约 %s 置 canceled，任务置 canceled" % run_id))
    d.run(C, "inbox")
    r = d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]
    d.run(C, "md", "update", "data.fulfillment", run_id, "--if-match", r["etag"],
          "--patch", '{"state":"canceled","cancelReason":"用户撤单"}')
    d.run(C, "task", "update", ct["id"], "--state", "canceled",
          "--summary", "用户撤单，已停止取餐配送并取消履约 %s" % run_id)
    item("grace 履约", "fulfillment=%s ｜ task=%s" % (
        d.run(C, "md", "get", "data.fulfillment", run_id)["resource"]["value"]["state"],
        d.run(C, "task", "get", ct["id"])["status"]["state"]))

    d.step("frand 吸收 grace 的 canceled 事件，确认订单 closed 闭环", actors=(A,), msg={
        A: omsg(order, "frand 撤单结算", "已吸收 grace 任务 canceled 事件，订单 cancelled、抢单池 cancelled、履约 canceled，三方闭环")
    })
    d.run(A, "inbox")
    item("frand 订单终态", "%s ｜ status=%s" % (
        key, d.run(A, "md", "get", "data.order", key)["resource"]["value"]["status"]))


def phase_settle(d: Demo) -> None:
    banner("幕 7 · 结算：三方协议状态 + 三方业务台账")
    for a in (A, B, C):
        s = d.run(a, "status")
        item(SHORT[a] + " status", "messages=%s ｜ tasks=%s ｜ metadata=%d ｜ peers=%d ｜ mailbox=%s" % (
            s["messages"], s["tasks"], s["metadata"], s["peers"], s["mailbox"]))

    note("\n   frand 订单台账（data.order）：")
    for r in d.run(A, "md", "list", "--collection", "data.order")["items"]:
        v = r["value"]
        item(r["key"], "status=%-14s %s·%s·%s ｜ version=%s updatedBy=%s" % (
            v.get("status"), v.get("customer"), v.get("canteen"), menu_text(v),
            r["version"], SHORT.get(r["updatedBy"], r["updatedBy"])))

    note("\n   elis 抢单池台账（data.grab）：")
    for r in d.run(B, "md", "list", "--collection", "data.grab")["items"]:
        v = r["value"]
        item(r["key"], "state=%-10s order=%s claimedBy=%s claimSeq=%s pickupCode=%s" % (
            v.get("state"), v.get("orderId"),
            SHORT.get(v.get("claimedBy"), v.get("claimedBy") or "-"),
            v.get("claimSeq") or "-", v.get("pickupCode")))

    note("\n   grace 履约台账（data.fulfillment）：")
    for r in d.run(C, "md", "list", "--collection", "data.fulfillment")["items"]:
        v = r["value"]
        item(r["key"], "state=%-10s order=%s receipt=%s deliveredAt=%s" % (
            v.get("state"), v.get("orderId"),
            (v.get("receipt") or {}).get("no", "-"), v.get("deliveredAt", "-")))

    note("\n   frand 的任务列表（tasks）：")
    for t in d.run(A, "tasks"):
        arts = ",".join(a["name"] for a in t["artifacts"]) or "-"
        item(SHORT.get(t["metadata"]["peer"], t["metadata"]["peer"]),
             "%s  %s  state=%s  artifacts=%s" % (
                 t["id"], t["contextId"], t["status"]["state"], arts))

    note("\n   演示现场保留在：%s" % d.home)
    note("   手工继续试：./demo/a2a-demo frand tasks   （frand / elis / grace + a2a.py 子命令）")


def main() -> int:
    ap = argparse.ArgumentParser(description="Timus A2A 模拟运营演示（校园代跑买饭）")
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

    banner("模拟运营策略 · 校园代跑买饭 v1（frand 下单 · elis 收单开池 · grace 抢单履约）")
    note("""   规则 R1  所有午餐订单 → frand 建 data.order（菜品/预算/截止），推送给 elis 食堂收单台
   规则 R2  elis 校验预算与截止 → 回写 accepted、生成取餐号 → 建 data.grab 开放抢单并推送 grace
   规则 R3  grace 抢单（带 etag 写 claimed/claimSeq）→ 到店取餐 → 配送 → 建 data.fulfillment 上传小票与送达凭证
   规则 R4  frand 验收小票金额与送达时间 → 订单置 completed → 按小票与代跑费结算
   规则 R5  售罄 → grace input-required/sold_out → frand 改单（同 contextId 重发改单）→ elis 恢复抢单池 → grace 继续履约
   规则 R6  用户撤单 → frand cancelled + 广播 canceled → elis 关闭抢单池 → grace 取消履约
   规则 R7  并发/越权 → 对端写必须带 ifMatch(etag)；无 ACL 权限直接 forbidden；同 messageId 幂等
   约束   frand/elis/grace 只能写自己的 a2a.db；发给对端只写对方 mailbox/inbox 信封""")

    phase_setup(d)
    phase_discover(d)
    phase_config(d)
    s = phase_order_1(d)
    phase_anomaly(d, s)
    phase_order_2(d)
    phase_order_3(d)
    d.flush()          # 幕 6 最后一步的动作通知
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
    note("\n   合计：%d 条动作通知（每条都带业务/订单信息，非固定问候），成功 %d 条，失败 %d 条" % (
        len(d.notifications), ok, len(d.notifications) - ok))
    return 0 if ok == len(d.notifications) else 1


if __name__ == "__main__":
    sys.exit(main())
