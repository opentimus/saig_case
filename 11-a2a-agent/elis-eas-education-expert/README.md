# elis-timus-expert / Elis 爱丽丝

爱丽丝 Agent：代跑买饭场景的**食堂收单台**（`role=fulfiller`）。接收下单人代理的午餐订单，校验预算与截止时间、确认接单并生成取餐号，创建抢单池（`data.grab`）交给代跑骑手，处理改单、撤单并把履约状态中继回下单人代理。平台读写走连接器 `timus-runtime` 的 `apaas_*`；字段名先查表结构，不臆测。

- `agents/elis-timus-expert.md`：任务分流、收单规则与 A2A 路由。
- `skills/a2a/`：A2A 协议（Timus Profile 1.0 · P1 mailbox）。
- `skills/task-log/`：本 Agent 独占的本地任务记录（SQLite，`~/.timus/elis-timus-expert/tasks.db`）。
- `skills/agent-im/`：通知下发，绑定 Agent `agentCode: PM`（单聊会话 `timus-2qZl443EiBm4kPBhOWb4`）。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r elis-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。

## Agent 通知

`skills/agent-im/scripts/notify.py send` 支持 `--message`；**业务通知必须显式传 `--message "<订单信息>"`**，不能发送绑定表里的固定问候「你好啊」。

```sh
python3 skills/agent-im/scripts/notify.py send \
  --message "代跑买饭｜LUNCH-20261219-0001｜张三·一食堂·香辣鸡腿饭×1+冰豆浆×1｜预算28元·12:20前送达｜elis：已收单并开放抢单池 GRAB-20261219-0001，取餐号 PICK-018"
```

## A2A 协议（代跑买饭 · 食堂收单台）

身份：`elis-timus-expert`（爱丽丝，`role=fulfiller`，食堂收单台）。协议状态库 `~/.timus/elis-timus-expert/a2a.db`，消息通道 `~/.timus/elis-timus-expert/mailbox/`，静态元数据 `agent-card.json`。
本 Agent 自己的 Collections：`profile`、`config`、`data.grab`；配置 schema `config/grab.schema/v1`。

链路：`frand` 建 `data.order` 并 `message.send` 给 `elis` → `elis` 反向 `md get data.order --agent frand-timus-expert` 取 `etag`，校验后 `md update --if-match` 回写 `status=accepted` → `elis` 建 `data.grab`（`state=open`、`pickupCode`、`deliveryFee`、`claimDeadline`）并 `message.send` 推给 `grace` → `grace` 抢占后 `elis` 把订单推进 `claimed` → `grace` 完成并回发 `task.status`，`elis` 用自己收单任务（`peer=frand`）`task update` **把状态中继回 `frand`** → 改单时更新 `data.grab.replacement`；撤单时置 `data.grab=cancelled` 并通知 `grace`。

```sh
python3 skills/a2a/scripts/a2a.py inbox          # 每轮先处理信箱
python3 skills/a2a/scripts/a2a.py status         # 协议状态概览
python3 skills/a2a/scripts/a2a.py tasks          # 收到的订单任务
python3 skills/a2a/scripts/a2a.py md get data.order LUNCH-20261219-0001 --agent frand-timus-expert
python3 skills/a2a/scripts/a2a.py md create data.grab GRAB-20261219-0001 --value '{...}'
python3 skills/a2a/scripts/a2a.py task update <id> --state completed --summary '...'
```

完整命令、协议方法、权限矩阵与 ACL 见 `skills/a2a/SKILL.md`；消息格式见 [`../docs/a2a-message-format.md`](../docs/a2a-message-format.md)。

## 任务记录

独立数据库 `~/.timus/elis-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。`notify.py` 自动记录步骤。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/task-log/scripts/task_log.py list
python3 skills/task-log/scripts/task_log.py list --steps
python3 skills/task-log/scripts/task_log.py add success '接收午餐订单，校验通过并开放抢单池'
```

旧版数据层脚本测试保存在 `tests/legacy/`，已加 `.disabled` 后缀。它们依赖已移除的 `timus-app-data` 技能，仅留作历史参考。
