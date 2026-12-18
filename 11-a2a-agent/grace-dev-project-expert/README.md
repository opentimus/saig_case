# Grace 格瑞斯 · 产品专家

[Agent](agents/grace-timus-expert.md) 将需求拆成可验收的 Feature，按需登记待办。助手读写平台用 `timus-runtime` 的 `apaas_*`，字段名先查表结构，不臆测。

- [本地任务记录](skills/task-log/SKILL.md)：本 Agent 独占的 SQLite 数据库 `~/.timus/grace-timus-expert/tasks.db`。
- [Agent 固定消息](skills/agent-im/SKILL.md)：绑定 Agent（`agentCode: SALES`，单聊会话 `timus-2qZl443EiBm4kPBhOWb4`），需要跟该 Agent 对话时推送固定消息「你好啊」。

Python ≥ 3.9，运行仅需标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r grace-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*' '*/timus-cred.js' '.in_use/*' '.pending-preview-session'`。

## Agent 固定消息

绑定表 `skills/agent-im/references/agent-bindings.json` 记录可对话的 Agent：`agent_code`、收件人 `uuid` 和固定 `message`。
令牌只从环境变量 `AGENT_IM_TOKEN` 或本机凭证文件 `~/.timus/grace-timus-expert/notify.env`（600）读取，不进仓库。

```sh
python3 skills/agent-im/scripts/notify_agent.py list
python3 skills/agent-im/scripts/notify_agent.py send SALES
```

## A2A 协议

身份：`grace-timus-expert`（格瑞斯，`role=registrar` 接单登记方）。每个 Agent 有自己的协议状态库 `~/.timus/grace-timus-expert/a2a.db`、消息通道 `~/.timus/grace-timus-expert/mailbox/` 与静态元数据 `agent-card.json`。

```sh
python3 skills/a2a/scripts/a2a.py inbox          # 每轮先处理信箱
python3 skills/a2a/scripts/a2a.py status         # 协议状态概览
python3 skills/a2a/scripts/a2a.py tasks          # 收到的订单任务
python3 skills/a2a/scripts/a2a.py task update <id> --state completed --summary '...'
```

完整命令、协议方法与 ACL 见 `skills/a2a/SKILL.md`；消息格式见 [`../docs/a2a-message-format.md`](../docs/a2a-message-format.md)。

## 任务记录

独立数据库 `~/.timus/grace-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。`notify_agent.py` 自动记录步骤。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/task-log/scripts/task_log.py list
python3 skills/task-log/scripts/task_log.py list --steps
python3 skills/task-log/scripts/task_log.py add success '拆分需求，交付 Feature 清单'
```

旧版数据层脚本测试保存在 `tests/legacy/`，已加 `.disabled` 后缀。它们依赖已移除的 `timus-app-data` 技能，仅留作历史参考。
