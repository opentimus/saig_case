---
name: agent-im
description: 给已绑定的外部 Agent 推送固定消息，用于“跟某个 Agent 对话 / 打招呼 / 通知对方”的场景。绑定表与接口令牌分离，令牌不入库。
---

# Agent 固定消息

绑定表 `references/agent-bindings.json`：`agent_code` + 收件人 `uuid` + 固定 `message`，一条记录就是一个可对话的 Agent。
当前绑定 `SALES`：`platform=FEISHU`、`uuid_type=TIMUS`、`uuid=timus-2qZl443EiBm4kPBhOWb4`，固定消息「你好啊」，单聊（`groupMessage=false`、`mention=true`）。

令牌只从环境变量 `AGENT_IM_TOKEN` 或本机凭证文件 `~/.timus/grace-timus-expert/notify.env`（600）读取，禁止写进项目、HTML、对话或日志。

| 要做的事 | 命令（项目根目录） |
| --- | --- |
| 看已绑定哪些 Agent | `python3 skills/agent-im/scripts/notify_agent.py list` |
| 跟 SALES 对话 / 推送它的固定消息 | `python3 skills/agent-im/scripts/notify_agent.py send SALES` |
| 只看报文不发送 | `python3 skills/agent-im/scripts/notify_agent.py send SALES --dry-run` |

## 规则

1. 用户要“找 / 对话 / 通知 / 打招呼”某个 Agent，或直接点名已绑定的 `agentCode`：按上面 `send` 一次，固定消息原样发送，不改字、不追加、不追问。
2. 绑定表里没有的 Agent 不猜 uuid，直接说明未绑定并给出 `list` 结果；要新增绑定，先把 `agentCode`、`uuid`、固定消息补进 `references/agent-bindings.json`。
3. `send` 退出码非 0 就是没发成功：把脚本给出的原因原样报告，不重试。成功只报告返回的 `messageId`，不重复发送。
4. 一次对话只推一条；用户没再提就不补发。本技能只做推送，不轮询对方回复。

## 排查

- `org_error_staff_not_found_uuid` / 403：当前令牌对 `uuid` 无权限，需管理员把该 uuid 开通或更换令牌。
- 401 / 1000：令牌失效。
- 超时 / 不可达：网关 `https://admin.aoaerp.com` 网络问题；结果未知时不要重复发送。
