# Timus A2A 演示 · 校园代跑买饭（模拟运营策略 v1）

> 一条命令跑完 `frand`（下单人代理 buyer）→ `elis`（食堂收单台 fulfiller）→ `grace`（代跑骑手 registrar）的完整 A2A 协议链路：
> **发现 → 握手 → 订单索引 → 下单 → 收单开池 → 抢单 → 取餐配送 → 凭证回传 → 验收结算 → 异常风控 → 售罄改单 → 撤单 → 结算**。
> 演示跑在**独立 HOME**（默认 `~/.timus-a2a-demo`），不碰真实 `~/.timus/<agent>/a2a.db`，也不动既有 `tasks.db`。
> 每个动作步骤完成后，由该步骤的动作方 Agent 调用**自己的** `skills/agent-im` 通知下发（真实调接口，见第 5 节），通知内容是这一单的业务信息。

## 1. 一条命令跑演示

```sh
cd /Users/wanbarry/saig_case/11-a2a-agent
python3 demo/order_ops_demo.py
```

- 每次运行前自动清空并重建 `~/.timus-a2a-demo`（幂等，可反复跑）。
- `--home PATH` 换一个演示 HOME。
- `--no-notify` 只跑协议、不调用 agent-im 通知（不产生任何飞书消息，但会打印每个步骤的通知文案）。
- 跑完现场保留在 `~/.timus-a2a-demo/.timus/<agentId>/{a2a.db, mailbox/, tasks.db}`，可用下面 wrapper 接着手玩。
- 退出码：所有动作通知都发成功返回 0；有任何一条通知失败返回 1（协议演示本身照常跑完，不会被通知失败中断）。

## 2. 模拟运营策略（规则 R1–R7）

| 规则 | 内容 | 协议落点 |
| --- | --- | --- |
| R1 收单校验 | frand 下单 → elis 反向读订单、校验预算与截止时间，带 `ifMatch` 回写 `status=accepted` + `pickupCode` | `metadata.get` + `metadata.update` |
| R2 开放抢单池 | elis 建 `data.grab`（open / 取餐号 / 配送费 / 抢单截止）并 `message.send` 推 grace | `metadata.create` + `message.send` |
| R3 抢单与履约 | grace 带 etag 抢占 `data.grab`（`claimSeq` 递增）、建 `data.fulfillment`、取餐配送、上传小票与送达凭证 | `metadata.update` + `metadata.create` + `task.update --artifact` |
| R4 状态中继 | grace 的 `task.status` 发回 elis，elis 用自己收单任务（peer=frand）`task update` **中继**给 frand | `task.status` 事件 + `task.update` |
| R5 售罄改单 | grace 发现售罄 → `sold_out` + `input-required` → frand 改单 → elis 更新 `data.grab` → grace 重新抢占（`claimSeq=2`）继续履约 | 同 contextId 新消息 + 任务状态回环 |
| R6 撤单 | frand 对 elis 收单任务 `task cancel` 广播 `task.status(canceled)` → elis 关池并通知 grace → grace 取消履约与任务 | `CancelTask` → `event task.status` |
| R7 并发/越权/幂等 | 对端写入必须带 `ifMatch(etag)`；无 ACL 权限直接 `forbidden`；同一 `messageId` 重放只建一单 | `etag_mismatch` 回带 `currentEtag`；ACL 拒绝；`message.send` 去重 |

**硬约束**：每个 Agent 只能写自己的 `a2a.db`；frand 发给 elis/grace 只是原子写对方 `mailbox/inbox/*.json`，不直接读/写对方数据库。elis/grace 反向操作 frand 的订单、elis 的抢单池也全部走协议（请求进对方信箱 → 对方处理 → 响应回自己的信箱）。

## 3. 演示剧本（幕 0–7）

| 幕 | 内容 | 关键结果 |
| --- | --- | --- |
| 幕 0 开场 | 三方各自 `init`：`a2a.db` + `mailbox` + 默认 `profile/config` 元数据 | 三个独立数据库，`tasks.db` 不动 |
| 幕 1 发现与握手 | `list` 读注册表 → `handshake elis/grace` 拿 Card + config（`grab.schema/v1`、`run.schema/v1`）+ channel + permissions → 吸收进 `peers` | frand 侧 `peers` 有 2 个，带对端权限集合 |
| 幕 2 运营配置 | frand 写路由索引 `index/order.lunch/v1`（targets=elis,grace；payloadRef=`data.order`） | 索引 `version=1` |
| 幕 3 订单 1 正常链路 | `LUNCH-20261219-0001` 张三·一食堂·香辣鸡腿饭×1+冰豆浆×1（预算 28 元，12:20）：frand 建 `data.order` → `send` elis → elis inbox 建 Task → elis 反向 `metadata.get` 取 etag → 带 `if-match` 回写 `accepted` → elis 建 `data.grab`（PICK-018，配送费 5 元，12:05 抢单截止）→ `send` grace → grace 反向 `metadata.get` 取 etag → 带 `if-match` 抢占（`claimSeq=1`）→ elis 回写订单 `claimed` → grace 建 `data.fulfillment`、`task update working→completed`（`proof` 制品，小票 RC-20261219-018，12:08:40 送达）→ elis 收事件后中继 `task.status` 回 frand → frand 反向 `metadata.get` 读 `data.fulfillment` → 验收回写 `completed` | 订单 `version=4 status=completed`；frand 的 elis 任务 `completed` 带 `delivery` 制品；elis `data.grab state=claimed`；grace `data.fulfillment state=delivered` |
| 幕 4 异常风控 | ① grace 想改 frand 的 `data.order` → `forbidden`；② elis 用过期 etag 改 `data.grab` → `etag_mismatch`（回带 `currentEtag`），换新 etag 重试成功；③ 同 `messageId` 重放 `message.send` 两次 → elis 只多 1 个任务 | 拒绝 / 冲突 / 幂等三类异常均符合协议 |
| 幕 5 订单 2 售罄改单 | `LUNCH-20261219-0002` 李四·二食堂·番茄牛腩面×1（预算 24 元，12:30）：elis 接单开池 → grace 抢占 → 到店发现售罄，`data.fulfillment state=sold_out`、任务 `input-required` → frand 确认改单为香菇滑鸡饭（差价 0 元）并同 contextId 重发 → elis 更新 `data.grab` 备注、回写订单 `accepted` → grace 重新抢占（`claimSeq=2`）、原任务 `input-required→working→completed`、新小票 RC-20261219-026（12:22:15 送达）→ elis 中继 → frand 验收 `completed` | 订单 `completed`，`data.grab state=completed claimSeq=2`，`data.fulfillment state=delivered` |
| 幕 6 订单 3 撤单 | `LUNCH-20261219-0003` 王五·三食堂·麻辣香锅×1（预算 35 元，12:40）：elis 接单开池、grace 抢占 → frand 收到用户撤单，订单置 `cancelled` 并对 elis 收单任务 `task cancel` → elis 吸收事件关池（`data.grab cancelled`）并 `send` 通知 grace → grace 把 `data.fulfillment canceled`、任务 `canceled` → elis 中继 canceled 回 frand | 三方状态闭环：订单 `cancelled` / 抢单池 `cancelled` / 履约 `canceled` |
| 幕 7 结算 | 三方 `status`（messages / tasks / metadata / peers / mailbox）+ frand `data.order` 台账 + elis `data.grab` 台账 + grace `data.fulfillment` 台账 + frand 的任务列表 | 见下方输出节选 |

## 4. 怎么自己试

### 4.1 一条命令（推荐）

```sh
cd /Users/wanbarry/saig_case/11-a2a-agent
python3 demo/order_ops_demo.py
```

### 4.2 手工接着玩演示现场（跑完 demo 之后）

wrapper `demo/a2a-demo` 把 `a2a.py` 跑在演示 HOME 里：

```sh
./demo/a2a-demo frand status                    # 下单人代理协议状态
./demo/a2a-demo frand tasks                     # frand 侧任务（含幂等/改单/撤单）
./demo/a2a-demo frand md list --collection data.order
./demo/a2a-demo frand peers
./demo/a2a-demo elis md list --collection data.grab
./demo/a2a-demo elis tasks
./demo/a2a-demo grace md list --collection data.fulfillment
./demo/a2a-demo grace messages --limit 5
./demo/a2a-demo frand list                      # 读注册表发现三个 Agent
A2A_DEMO_HOME=~/.timus-a2a-demo ./demo/a2a-demo frand card --agent elis-timus-expert
```

查看原始信封（协议落盘的真实 JSON）：

```sh
ls ~/.timus-a2a-demo/.timus/elis-timus-expert/mailbox/archive/
cat ~/.timus-a2a-demo/.timus/elis-timus-expert/mailbox/archive/<最新>.json
```

### 4.3 真实 HOME（只读试，不影响真实状态）

在各自插件根目录跑：

```sh
cd /Users/wanbarry/saig_case/11-a2a-agent/frand-eas-learn-expert && python3 skills/a2a/scripts/a2a.py list
cd /Users/wanbarry/saig_case/11-a2a-agent/frand-eas-learn-expert && python3 skills/a2a/scripts/a2a.py status
cd /Users/wanbarry/saig_case/11-a2a-agent/frand-eas-learn-expert && python3 skills/a2a/scripts/a2a.py card --agent elis-timus-expert
```

⚠️ 不要用真实 HOME 跑 `demo/order_ops_demo.py`（它会写入订单/任务/消息）；要清零真实库请明确说，不要手工删 `a2a.db`。

### 4.4 回归测试

```sh
cd /Users/wanbarry/saig_case/11-a2a-agent/frand-eas-learn-expert && python3 -m unittest discover -s tests
cd /Users/wanbarry/saig_case/11-a2a-agent/elis-eas-education-expert && python3 -m unittest discover -s tests
cd /Users/wanbarry/saig_case/11-a2a-agent/grace-dev-project-expert && python3 -m unittest discover -s tests
```

## 5. 每个动作后的 Agent 通知下发（skills/agent-im）

每个动作步骤（`[01]`…`[43]`）在步骤末尾由**动作方 Agent** 调用自己的通知脚本，各 Agent 用各自的绑定与令牌，互不代发；并由 `--message` 传入本次动作的订单业务文案：

| Agent | 自己的脚本 | 调用 | 绑定目标 | 凭证来源（只读注入子进程 env） |
| --- | --- | --- | --- | --- |
| `frand` 下单人代理 | `frand-eas-learn-expert/skills/agent-im/scripts/notify_agent.py` | `send PMO --message "<订单信息>"` | `PMO` | 环境变量 `AGENT_IM_TOKEN` |
| `elis` 食堂收单台 | `elis-eas-education-expert/skills/agent-im/scripts/notify.py` | `send --message "<订单信息>"` | `PM` | `API_BASE_URL` + `TIMUS_ELIS_NOTIFY_TOKEN` |
| `grace` 代跑骑手 | `grace-dev-project-expert/skills/agent-im/scripts/notify_agent.py` | `send SALES --message "<订单信息>"` | `SALES` | 环境变量 `AGENT_IM_TOKEN` |

- 一次运行共 **63 条动作通知**，覆盖 42 个动作步骤：`frand` 25、`elis` 21、`grace` 17；`[11]`（查看落盘信封）是纯读文件、没有动作方，不发通知。
- 双向动作（elis 反向 `metadata.get/update` 订单、grace 反向 `metadata.get/update` 抢单池、grace 越权尝试、elis 冲突重试、elis 中继 `task.status`）由**发起方与资源方各自**发一次。
- 凭证只从本机既有 `~/.timus/elis-timus-expert/notify.env`、`~/.timus/grace-timus-expert/notify.env`、`~/.workbuddy/mcp-servers/timus-runtime-connector/.env.local` 只读加载进子进程环境变量，**不写入仓库、不打印**。
- 通知脚本跑在**演示 HOME** 里，其 `skills/task-log` 步骤记账写入 `~/.timus-a2a-demo/.timus/<agentId>/tasks.db`，真实 `~/.timus/<agentId>/tasks.db` 不受影响。
- 通知文案由 `omsg()` 生成，**必须包含订单业务信息**：订单号 / 下单人 / 食堂 / 菜品 / 预算 / 截止时间 + 动作方与结果，例如
  `代跑买饭｜LUNCH-20261219-0001｜张三·一食堂·香辣鸡腿饭×1+冰豆浆×1｜预算28元·12:20前送达｜frand 下单：data.order 已创建（created），待推送 elis 收单台`。
  绑定表里的固定消息「你好啊」只是未传 `--message` 时的兼容默认值，demo 永不使用。
- 幕 0–2 尚未创建订单，发的是本次代跑买饭的上线准备 / 发现握手 / 路由配置业务信息；从幕 3 起，所有订单相关通知都带订单号与菜品信息。
- 如果通知失败，demo 打印 `⚠️ … 失败 ｜ 原因` 并继续，最后在"通知下发台账"里汇总成功/失败数。
- 每一步打印 `📣 [NN] <agent> 通知下发（agent-im → <目标>）：已发送 ｜ messageId=…`。

## 6. 相关文档

- 设计方案：`../docs/A2A协议设计方案.md`
- 消息格式（JSON）：`../docs/a2a-message-format.md`、`../docs/a2a-message.schema.json`
- 演示脚本：`order_ops_demo.py`、wrapper：`a2a-demo`
