#!/usr/bin/env python3
"""向本 Agent 绑定的会话（agentCode PM）推送固定消息。纯标准库。

配置：skills/agent-im/references/agent-binding.json（agentCode / platform / uuidType / uuid / message / ext）。
日志：~/.timus/elis-timus-expert/tasks.db（kind=step，summary=通知已推送 <message-id>）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
ROOT = SKILL.parents[1]
BINDING = SKILL / "references" / "agent-binding.json"
ENDPOINT = "/api/im/normal/dify/thirdImMsg/send"
ENV_FILE = Path.home() / ".workbuddy/mcp-servers/timus-runtime-connector/.env.local"
TOKEN_FILE = Path.home() / ".timus/elis-timus-expert/notify.env"
TIMEOUT = 20

# 本 Agent 自己的任务记录脚本（skills/task-log）
sys.path.insert(0, str(ROOT / "skills/task-log/scripts"))


class ToolError(Exception):
    """脚本可预期的用户输入错误。"""


def emit_error(err: BaseException, label: str = "参数错误") -> None:
    print("{}：{}".format(label, err), file=sys.stderr)


def _read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_config() -> tuple[str, str]:
    """返回 (API_BASE_URL, token)。令牌只从环境变量或本机凭证文件读取，不写入仓库、日志、对话。"""
    env = os.environ
    base = str(env.get("API_BASE_URL") or "").strip()
    token = str(env.get("TIMUS_ELIS_NOTIFY_TOKEN") or env.get("CLIENT_TOKEN") or "").strip()
    if not base or not token:
        for path in (TOKEN_FILE, ENV_FILE):
            file_values = _read_env(path)
            base = base or str(file_values.get("API_BASE_URL") or "").strip()
            token = token or str(file_values.get("TIMUS_ELIS_NOTIFY_TOKEN")
                                 or file_values.get("CLIENT_TOKEN") or "").strip()
            if base and token:
                break
    if not base:
        raise ToolError("未解析到网关地址 API_BASE_URL（环境变量 / {}）".format(TOKEN_FILE))
    if not token:
        raise ToolError("未解析到通知令牌（环境变量 TIMUS_ELIS_NOTIFY_TOKEN / {}）".format(TOKEN_FILE))
    return base.rstrip("/"), token


def load_binding() -> dict:
    try:
        binding = json.loads(BINDING.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ToolError("未找到 Agent 绑定配置：{}".format(BINDING))
    except json.JSONDecodeError as err:
        raise ToolError("绑定配置不是合法 JSON：{}".format(err))
    for key in ("agentCode", "platform", "uuidType", "uuid", "message"):
        if not str(binding.get(key) or "").strip():
            raise ToolError("绑定配置缺字段：{}".format(key))
    return binding


def payload_from(binding: dict, message: str | None = None) -> dict:
    """按绑定表拼请求体；传 message 时用本次业务文案（如订单信息）覆盖绑定表固定文案。"""
    ext = binding.get("ext") or {}
    return {
        "agentCode": binding["agentCode"],
        "platform": binding["platform"],
        "uuidType": binding["uuidType"],
        "uuid": binding["uuid"],
        "message": message.strip() if message is not None else binding["message"],
        "ext": {
            "groupMessage": bool(ext.get("groupMessage", False)),
            "groupChatId": str(ext.get("groupChatId", "")),
            "mention": bool(ext.get("mention", False)),
        },
    }


def _log(summary: str, status: str) -> None:
    try:
        from task_log import record
        record("step", summary, status)
    except Exception as err:  # 日志失败不影响推送结论，但要告知
        print("未能保存本地步骤日志：{}".format(err), file=sys.stderr)


def send(binding: dict, timeout: int = TIMEOUT, message: str | None = None) -> dict:
    if message is not None and not message.strip():
        raise ToolError("--message 不能为空")
    base, token = load_config()
    payload = payload_from(binding, message)
    request = urllib.request.Request(
        base + ENDPOINT,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + token},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        status = err.code
        body = err.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as err:
        raise ToolError("通知接口不可达：{}".format(err))
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        data = None
    result = {"httpStatus": status, "response": data if data is not None else body,
              "sent": bool(status == 200 and isinstance(data, dict) and data.get("data"))}
    if result["sent"]:
        _log("通知已推送 {}".format(data["data"]), "success")
    else:
        code = data.get("errorCode") if isinstance(data, dict) else status
        _log("通知推送失败 {}".format(code), "failed")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="向绑定的 Agent 会话推送固定消息")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("show", help="只看当前绑定配置（不发送）")
    p_send = sub.add_parser("send", help="推送消息（默认绑定表固定文案，可 --message 覆盖）")
    p_send.add_argument("--message", default=None,
                        help="本次业务文案（如订单信息）；不传则原样发送绑定表固定文案")
    p_send.add_argument("--timeout", type=int, default=TIMEOUT)
    args = parser.parse_args()
    try:
        binding = load_binding()
        if args.command == "show":
            print(json.dumps({"endpoint": ENDPOINT, "binding": payload_from(binding)},
                             ensure_ascii=False, indent=2))
            return 0
        result = send(binding, args.timeout, args.message)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["sent"] else 2
    except ToolError as err:
        emit_error(err, "通知失败")
        return 2


if __name__ == "__main__":
    sys.exit(main())
