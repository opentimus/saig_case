#!/usr/bin/env python3
"""给已绑定的 Agent 推送固定消息（thirdImMsg/send）。纯标准库。

绑定表：skills/agent-im/references/agent-bindings.json（只含 agentCode / uuid / 固定消息，不含凭证）。
令牌只从环境变量 AGENT_IM_TOKEN 或本机凭证文件 ~/.timus/grace-timus-expert/notify.env 读取：
禁止写入项目文件、HTML、对话或日志。

用法：
  notify_agent.py list                    列出已绑定的 Agent
  notify_agent.py send SALES              给 SALES 推送它的固定消息（绑定表文案，如「你好啊」）
  notify_agent.py send SALES --message 文案  用本次业务文案（如订单信息）覆盖绑定表固定文案
  notify_agent.py send SALES --dry-run    只打印请求报文（不含令牌），不发送
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[1] / "references"
DEFAULT_BINDINGS = REFERENCES / "agent-bindings.json"
TOKEN_ENV = "AGENT_IM_TOKEN"
DEFAULT_TIMEOUT = 15.0
CRED_ENV = Path.home() / ".timus" / "grace-timus-expert" / "notify.env"
CONNECTOR_ENV = Path.home() / ".workbuddy" / "mcp-servers" / "timus-runtime-connector" / ".env.local"

# 本 Agent 自己的任务记录脚本（skills/task-log）
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "task-log" / "scripts"))


class ToolError(Exception):
    """脚本可预期的用户输入错误。"""


def emit_error(err: BaseException, label: str = "参数错误") -> None:
    print("{}：{}".format(label, err), file=sys.stderr)


REQUIRED = ("agent_code", "endpoint", "platform", "uuid_type", "uuid", "message", "ext")


def load_bindings(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as err:
        raise ToolError("无法读取绑定表：{}".format(err))
    except ValueError as err:
        raise ToolError("绑定表不是合法 JSON：{}".format(err))
    agents = data.get("agents") if isinstance(data, dict) else None
    if not isinstance(agents, dict) or not agents:
        raise ToolError("绑定表缺少 agents 节点：{}".format(path))
    return agents


def resolve_agent(agents: dict, key: str) -> dict:
    """按绑定名或 agentCode 查绑定；找不到就报错，不猜。"""
    wanted = key.strip()
    if wanted in agents:
        return agents[wanted]
    for name, binding in agents.items():
        if binding.get("agent_code") == wanted:
            return binding
    known = "、".join(sorted(agents))
    raise ToolError("未绑定该 Agent：{}（已绑定：{}）".format(wanted, known))


def build_payload(binding: dict) -> dict:
    """固定消息原样取绑定表，不改写、不追加。"""
    missing = [k for k in REQUIRED if not binding.get(k) and k != "message"]
    if missing:
        raise ToolError("绑定缺字段：{}".format("、".join(missing)))
    return {
        "agentCode": binding["agent_code"],
        "platform": binding["platform"],
        "uuidType": binding["uuid_type"],
        "uuid": binding["uuid"],
        "message": binding["message"],
        "ext": binding["ext"],
    }


def _read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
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


def load_token() -> str:
    """令牌：环境变量 AGENT_IM_TOKEN → 本机凭证文件 → 连接器凭证。不入库、不回显。"""
    token = os.environ.get(TOKEN_ENV, "").strip()
    if token:
        return token
    for path in (CRED_ENV, CONNECTOR_ENV):
        values = _read_env(path)
        token = str(values.get(TOKEN_ENV) or values.get("CLIENT_TOKEN") or "").strip()
        if token:
            return token
    raise ToolError("缺少令牌：请设置环境变量 {} 或写入 {}（权限 600）".format(TOKEN_ENV, CRED_ENV))


def post(endpoint: str, token: str, payload: dict, timeout: float) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(endpoint, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + token,
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", "replace")
        raise ToolError("接口返回 HTTP {}：{}".format(err.code, raw[:200].strip()))
    except urllib.error.URLError as err:
        raise ToolError("无法连接接口：{}".format(err.reason))
    except OSError as err:
        raise ToolError("请求失败：{}".format(err))
    try:
        result = json.loads(raw)
    except ValueError:
        raise ToolError("接口返回非 JSON：{}".format(raw[:200].strip()))
    if not isinstance(result, dict):
        raise ToolError("接口返回异常：{}".format(raw[:200].strip()))
    if result.get("errorCode"):
        raise ToolError("接口报错：{}".format(result.get("errorCode")))
    if not result.get("data"):
        raise ToolError("接口未返回消息 ID：{}".format(raw[:200].strip()))
    return result


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="给已绑定的 Agent 推送固定消息")
    parser.add_argument("--bindings", default=str(DEFAULT_BINDINGS), help="绑定表 JSON 路径")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="列出已绑定的 Agent")
    send = sub.add_parser("send", help="给已绑定的 Agent 推送固定消息")
    send.add_argument("agent", help="绑定名或 agentCode，如 SALES")
    send.add_argument("--message", default=None,
                      help="本次业务文案（如订单信息）；不传则原样发送绑定表固定文案")
    send.add_argument("--dry-run", action="store_true", help="只打印请求报文（不含令牌）")
    send.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="超时秒数")
    args = parser.parse_args(argv)

    bindings = Path(args.bindings).expanduser()
    try:
        agents = load_bindings(bindings)
        if args.command == "list":
            print(json.dumps([
                {k: b.get(k) for k in ("agent_code", "platform", "uuid_type", "uuid")}
                for b in agents.values()
            ], ensure_ascii=False))
            return 0
        binding = resolve_agent(agents, args.agent)
        payload = build_payload(binding)
        if args.message is not None:
            text = args.message.strip()
            if not text:
                raise ToolError("--message 不能为空")
            payload["message"] = text
        if args.dry_run:
            print(json.dumps({"endpoint": binding["endpoint"], "payload": payload}, ensure_ascii=False))
            return 0
        token = load_token()
        result = post(binding["endpoint"], token, payload, args.timeout)
        print(json.dumps({
            "agentCode": payload["agentCode"],
            "uuid": payload["uuid"],
            "messageId": result.get("data"),
            "traceId": result.get("traceId"),
        }, ensure_ascii=False))
        return 0
    except ToolError as err:
        emit_error(err, "推送失败")
        return 2


STEP_LABELS = {"list": "查看 Agent 绑定", "send": "推送 Agent 固定消息"}


def run() -> int:
    """命令行入口：带本地步骤记账（失败也不影响业务结果）。"""
    try:
        from task_log import run_step
    except ImportError:
        return main()
    argv = sys.argv[1:]
    command = next((a for a in argv if a in STEP_LABELS), "")
    return run_step(STEP_LABELS.get(command, "查看 Agent 绑定"), main, argv)


if __name__ == "__main__":
    sys.exit(run())
