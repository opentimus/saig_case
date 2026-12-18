# elis-timus-expert / Elis 爱丽丝

爱丽丝 Agent：教务数据查改删与本地任务记录。平台读写走连接器 `timus-runtime` 的 `apaas_*`；字段名先查表结构，不臆测。

- `agents/elis-timus-expert.md`：任务分流与操作规则。
- `skills/task-log/`：本 Agent 独占的本地任务记录（SQLite，`~/.timus/elis-timus-expert/tasks.db`）。
- `skills/agent-im/`：绑定 Agent（`agentCode: PM`，单聊会话 `timus-2qZl443EiBm4kPBhOWb4`），需要跟该 Agent 对话时推送固定消息「你好啊」。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r elis-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。

## A2A 协议

身份：`elis-timus-expert`（爱丽丝，`role=fulfiller` 接单履约方）。每个 Agent 有自己的协议状态库 `~/.timus/elis-timus-expert/a2a.db`、消息通道 `~/.timus/elis-timus-expert/mailbox/` 与静态元数据 `agent-card.json`。

```sh
python3 skills/a2a/scripts/a2a.py inbox          # 每轮先处理信箱
python3 skills/a2a/scripts/a2a.py status         # 协议状态概览
python3 skills/a2a/scripts/a2a.py tasks          # 收到的订单任务
python3 skills/a2a/scripts/a2a.py task update <id> --state completed --summary '...'
```

完整命令、协议方法与 ACL 见 `skills/a2a/SKILL.md`；消息格式见 [`../docs/a2a-message-format.md`](../docs/a2a-message-format.md)。

## 任务记录

独立数据库 `~/.timus/elis-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。`notify.py` 自动记录步骤。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/task-log/scripts/task_log.py list
python3 skills/task-log/scripts/task_log.py list --steps
python3 skills/task-log/scripts/task_log.py add success '查询课程余量，返回可选数量'
```

旧版数据层脚本测试保存在 `tests/legacy/`，已加 `.disabled` 后缀。它们依赖已移除的 `timus-app-data` 技能，仅留作历史参考。
