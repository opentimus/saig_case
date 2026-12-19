---
name: agent-im
description: 当需要与 Elis 绑定的 Agent（PM）对话时，向该会话推送固定消息「你好啊」。
---

# Agent 消息推送

绑定关系保存在 `references/agent-binding.json`：`agentCode=PM`、`platform=FEISHU`、`uuidType=TIMUS`、`uuid=timus-2qZl443EiBm4kPBhOWb4`，固定消息「你好啊」，单聊（`groupMessage=false`、`mention=false`）。

## 什么时候用

用户明确要求「跟这个 Agent 对话 / 通知这个 Agent / 让它处理」时，推送固定消息触发它；普通聊天、查询本平台数据不需要推送。

## 命令

```sh
python3 skills/agent-im/scripts/notify.py send
```

- `show` 只打印当前绑定配置，不发送。
- 推送 POST `{API_BASE_URL}/api/im/normal/dify/thirdImMsg/send`，请求体取自绑定文件，不在脚本里拼字段。
- 成功：HTTP 200 且返回 `data`（飞书 `om_` 消息 ID），stdout 输出 `{"httpStatus":200,"response":{...},"sent":true}`，退出码 0。
- 失败：非 200 或 `data` 为空，退出码 2，保留 `errorCode` / `errorMessage` / `traceId`，**不重试**（避免重复打扰）。
- 每次成功 / 失败自动写一条本地步骤日志（`~/.timus/elis-timus-expert/tasks.db`，只记消息 ID 或错误码）。

## 凭证与安全

令牌只从环境变量 `TIMUS_ELIS_NOTIFY_TOKEN` / `CLIENT_TOKEN` 或本机文件 `~/.timus/elis-timus-expert/notify.env`（600）读取，**不写入本仓库任何文件、日志、消息或对话**。绑定文件只含非敏感的会话标识与消息文案。

## 排查

- `org_error_staff_not_found_uuid` / 403：当前令牌对 `uuid` 无权限，需管理员把该 uuid 开通或更换令牌。
- 401 / 1000：令牌失效。
- 超时 / 不可达：网关 `https://admin.aoaerp.com` 网络问题；结果未知时不要重复发送。
