# frand-timus-expert / Frand 弗兰德

弗兰德 Agent：学习助理 + Timus 数据维护。平台读写走连接器 `timus-runtime` 的 `apaas_*`；字段名先查表结构，不臆测。

- `agents/frand-timus-expert.md`：铁律与路由。
- `skills/task-log/`：本 Agent 独占的本地任务记录（SQLite，`~/.timus/frand-timus-expert/tasks.db`）。
- `skills/agent-im/`：已绑定 Agent 的固定消息推送，绑定表 `references/agent-bindings.json`（PMO）。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r frand-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。

## Agent 固定消息

绑定表 `skills/agent-im/references/agent-bindings.json` 记录可对话的 Agent：`agent_code`、收件人 `uuid` 和固定 `message`。
令牌只从环境变量 `AGENT_IM_TOKEN` 读取，不进仓库。

```sh
python3 skills/agent-im/scripts/notify_agent.py list
export AGENT_IM_TOKEN=...   # 接口令牌
python3 skills/agent-im/scripts/notify_agent.py send PMO
```

## A2A 协议

身份：`frand-timus-expert`（弗兰德，`role=buyer` 下单方）。每个 Agent 有自己的协议状态库 `~/.timus/frand-timus-expert/a2a.db`、消息通道 `~/.timus/frand-timus-expert/mailbox/` 与静态元数据 `agent-card.json`。

```sh
python3 skills/a2a/scripts/a2a.py list           # 发现 Agent
python3 skills/a2a/scripts/a2a.py handshake elis-timus-expert
python3 skills/a2a/scripts/a2a.py inbox          # 每轮先处理信箱
python3 skills/a2a/scripts/a2a.py status         # 协议状态概览
```

完整命令、协议方法与 ACL 见 `skills/a2a/SKILL.md`；消息格式见 [`../docs/a2a-message-format.md`](../docs/a2a-message-format.md)。

## 任务记录

独立数据库 `~/.timus/frand-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。`notify_agent.py` 自动记录步骤。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/task-log/scripts/task_log.py list
python3 skills/task-log/scripts/task_log.py list --steps
python3 skills/task-log/scripts/task_log.py add success '查询课程余量，返回可选数量'
```

旧版数据层脚本测试保存在 `tests/legacy/`，已加 `.disabled` 后缀。它们依赖已移除的 `timus-app-data` 技能，仅留作历史参考。
