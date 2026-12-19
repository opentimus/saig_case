# Grace 格瑞斯 · 代跑骑手

[Agent](agents/grace-timus-expert.md)：代跑买饭场景的**代跑骑手**（`role=registrar`）。从收单台开放的抢单池抢单，到店取餐、配送，上传小票与送达凭证，建 `data.fulfillment` 回写履约结果，并处理售罄改单与撤单。读写平台用 `timus-runtime` 的 `apaas_*`，字段名先查表结构，不臆测。

- [A2A 协议](skills/a2a/SKILL.md)：协议状态库 `~/.timus/grace-timus-expert/a2a.db`、消息通道 `~/.timus/grace-timus-expert/mailbox/`、静态元数据 `agent-card.json`。
- [本地任务记录](skills/task-log/SKILL.md)：本 Agent 独占的 SQLite 数据库 `~/.timus/grace-timus-expert/tasks.db`。
- [Agent 通知](skills/agent-im/SKILL.md)：绑定 Agent `agentCode: SALES`（单聊会话 `timus-2qZl443EiBm4kPBhOWb4`）。

Python ≥ 3.9，运行仅需标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r grace-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*' '*/timus-cred.js' '.in_use/*' '.pending-preview-session'`。

## Agent 通知

绑定表 `skills/agent-im/references/agent-bindings.json` 记录可通知的 Agent：`agent_code`、收件人 `uuid` 和默认 `message`。
令牌只从环境变量 `AGENT_IM_TOKEN` 或本机凭证文件 `~/.timus/grace-timus-expert/notify.env`（600）读取，不进仓库。**业务通知必须显式传 `--message "<订单信息>"`**，不能发送绑定表里的固定问候「你好啊」。

```sh
python3 skills/agent-im/scripts/notify_agent.py list
python3 skills/agent-im/scripts/notify_agent.py send SALES \
  --message "代跑买饭｜LUNCH-20261219-0001｜张三·一食堂·香辣鸡腿饭×1+冰豆浆×1｜预算28元｜grace：已抢单并取餐，取餐号 PICK-018"
```

## A2A 协议（代跑买饭 · 代跑骑手）

身份：`grace-timus-expert`（格瑞斯，`role=registrar`，代跑骑手）。协议状态库 `~/.timus/grace-timus-expert/a2a.db`，消息通道 `~/.timus/grace-timus-expert/mailbox/`，静态元数据 `agent-card.json`。
本 Agent 自己的 Collections：`profile`、`config`、`data.fulfillment`；配置 schema `config/run.schema/v1`。

链路：`elis` 建 `data.grab` 并 `message.send` 给 `grace` → `grace` 反向 `md get data.grab --agent elis-timus-expert` 取 `etag`，带 `--if-match` 抢占（`state=claimed`、`claimedBy`、`claimSeq`）→ 本地建 `data.fulfillment/<runId>`，`task update` 推进 `working → picked_up → delivering` → 送达后写入 `receipt` / `deliveredAt` / `proof` 并 `task update --state completed --artifact proof=...` → 事件发回 `elis`（由 `elis` 中继回 `frand`）。售罄置 `sold_out` + `input-required`，收到改单后重新抢占；撤单置 `canceled`。

```sh
python3 skills/a2a/scripts/a2a.py inbox          # 每轮先处理信箱
python3 skills/a2a/scripts/a2a.py status         # 协议状态概览
python3 skills/a2a/scripts/a2a.py tasks          # 收到的订单任务
python3 skills/a2a/scripts/a2a.py md get data.grab GRAB-20261219-0001 --agent elis-timus-expert
python3 skills/a2a/scripts/a2a.py task update <id> --state completed --summary '...' --artifact 'proof={...}'
```

完整命令、协议方法、权限矩阵与 ACL 见 `skills/a2a/SKILL.md`；消息格式见 [`../docs/a2a-message-format.md`](../docs/a2a-message-format.md)。

## 任务记录

独立数据库 `~/.timus/grace-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。`notify_agent.py` 自动记录步骤。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/task-log/scripts/task_log.py list
python3 skills/task-log/scripts/task_log.py list --steps
python3 skills/task-log/scripts/task_log.py add success '抢占午餐订单并完成配送，回传凭证'
```

旧版数据层脚本测试保存在 `tests/legacy/`，已加 `.disabled` 后缀。它们依赖已移除的 `timus-app-data` 技能，仅留作历史参考。
