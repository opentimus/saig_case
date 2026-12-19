# frand-timus-expert / Frand 弗兰德

弗兰德 Agent：代跑买饭场景的**下单人代理**（`role=buyer`）。把用户的午餐需求结构化下单，推给食堂收单台，跟踪抢单 / 取餐 / 配送，验收并结算。平台读写走连接器 `timus-runtime` 的 `apaas_*`；字段名先查表结构，不臆测。

- `agents/frand-timus-expert.md`：铁律、A2A 路由与记账规则。
- `skills/a2a/`：A2A 协议（Timus Profile 1.0 · P1 mailbox）：发现、握手、下单、跟踪、改单、撤单、验收。
- `skills/task-log/`：本 Agent 独占的本地任务记录（SQLite，`~/.timus/frand-timus-expert/tasks.db`）。
- `skills/agent-im/`：绑定 Agent 的通知下发，绑定表 `references/agent-bindings.json`（PMO）。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r frand-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。

## Agent 通知

绑定表 `skills/agent-im/references/agent-bindings.json` 记录可通知的 Agent：`agent_code`、收件人 `uuid` 和默认 `message`。
令牌只从环境变量 `AGENT_IM_TOKEN` 读取，不进仓库。**业务通知必须显式传 `--message "<订单信息>"`**，不能发送绑定表里的固定问候「你好啊」。

```sh
python3 skills/agent-im/scripts/notify_agent.py list
export AGENT_IM_TOKEN=...
python3 skills/agent-im/scripts/notify_agent.py send PMO \
  --message "代跑买饭｜LUNCH-20261219-0001｜张三·一食堂·香辣鸡腿饭×1+冰豆浆×1｜预算28元·12:20前送达｜frand：已下单"
```

## A2A 协议（代跑买饭 · 下单人代理）

身份：`frand-timus-expert`（弗兰德，`role=buyer`，下单人代理）。协议状态库 `~/.timus/frand-timus-expert/a2a.db`，消息通道 `~/.timus/frand-timus-expert/mailbox/`，静态元数据 `agent-card.json`。
本 Agent 自己的 Collections：`profile`、`config`、`index`、`data.order`；路由索引 `index/order.lunch/v1`。

链路：`frand` 建 `data.order` 并经 `message.send` 推给 `elis` → `elis` 校验后回写 `accepted`、建 `data.grab` 推给 `grace` → `grace` 抢占并履约、建 `data.fulfillment` 回传凭证 → `elis` 中继 `task.status` 回 `frand` → `frand` 读 `data.fulfillment` 验收并置 `completed`。
售罄时 `frand` 改单重发；撤单时 `frand` 对 `elis` 收单任务 `task cancel`，由 `elis` 关池、`grace` 取消履约。

```sh
python3 skills/a2a/scripts/a2a.py inbox          # 每轮先处理信箱
python3 skills/a2a/scripts/a2a.py list           # 发现 Agent
python3 skills/a2a/scripts/a2a.py handshake elis-timus-expert
python3 skills/a2a/scripts/a2a.py md create data.order LUNCH-20261219-0001 --value '{...}'
python3 skills/a2a/scripts/a2a.py status         # 协议状态概览
```

完整命令、协议方法、权限矩阵与 ACL 见 `skills/a2a/SKILL.md`；消息格式见 [`../docs/a2a-message-format.md`](../docs/a2a-message-format.md)。

## 任务记录

独立数据库 `~/.timus/frand-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。`notify_agent.py` 自动记录步骤。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/task-log/scripts/task_log.py list
python3 skills/task-log/scripts/task_log.py list --steps
python3 skills/task-log/scripts/task_log.py add success '创建午餐订单并推送给食堂收单台，等待接单'
```

旧版数据层脚本测试保存在 `tests/legacy/`，已加 `.disabled` 后缀。它们依赖已移除的 `timus-app-data` 技能，仅留作历史参考。
