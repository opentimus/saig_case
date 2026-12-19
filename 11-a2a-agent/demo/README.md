# Timus A2A 演示 · 开学季选课教材履约（模拟运营策略 v1）

> 一条命令跑完 `frand`（下单方）→ `elis`（接单履约方）→ `grace`（接单登记方）的完整 A2A 协议链路：
> **发现 → 握手 → 配置索引 → 下单 → 履约回写 → 登记待办 → 异常风控 → 撤单 → 结算**。
> 演示跑在**独立 HOME**（默认 `~/.timus-a2a-demo`），不碰真实 `~/.timus/<agent>/a2a.db`，也不动既有 `tasks.db`。
> 每个动作步骤完成后，由该步骤的动作方 Agent 调用**自己的** `skills/agent-im` 通知下发（真实调接口，见第 5 节），通知内容是该动作的订单/业务信息。

## 1. 一条命令跑演示

```sh
cd /Users/wanbarry/saig_case/11-a2a-agent
python3 demo/order_ops_demo.py
```

- 每次运行前自动清空并重建 `~/.timus-a2a-demo`（幂等，可反复跑）。
- `--home PATH` 换一个演示 HOME。
- `--no-notify` 只跑协议、不调用 agent-im 通知（不产生任何飞书消息）。
- 跑完现场保留在 `~/.timus-a2a-demo/.timus/<agentId>/{a2a.db, mailbox/, tasks.db}`，可用下面 wrapper 接着手玩。
- 退出码：所有动作通知都发成功返回 0；有任何一条通知失败返回 1（协议演示本身照常跑完，不会被通知失败中断）。

## 2. 模拟运营策略（规则 R1–R6）

| 规则 | 内容 | 协议落点 |
| --- | --- | --- |
| R1 履约校验 | 所有订单 → `elis` 校验名额并排课，回写订单 `status / seatCheck / allocations` | `metadata.get` + `metadata.update`（带 `ifMatch`） |
| R2 登记待办 | 所有订单 → `grace` 在 A 的 `data.order_note` 建 / 改 / 删待办 | `metadata.create/update/delete` |
| R3 满额候补 | 名额已满 → `status=waitlisted`，`grace` 登记候补补货待办（P0） | 同上，`waitlistNo` 写回订单 |
| R4 用户撤单 | A 本地 `task.cancel` + 广播 `task.status(canceled)`，订单资源置 `cancelled` | `CancelTask` → `event task.status` |
| R5 并发/越权 | 对端写入必须带 `ifMatch(etag)`；无 ACL 权限直接 `forbidden` | `etag_mismatch` 回带 `currentEtag`；ACL 拒绝 |
| R6 幂等 | 同一 `messageId` 重放只建一单；信封 `id` 重复投递直接跳过 | `message.send` 去重 + 收件箱去重 |

**硬约束**：每个 Agent 只能写自己的 `a2a.db`；A 发给 B/C 只是原子写对方 `mailbox/inbox/*.json`，A 不直接读/写对方数据库。B/C 反向操作 A 的资源也全部走协议（请求进 A 的信箱 → A 处理 → 响应回 B/C 的信箱）。

## 3. 演示剧本（幕 0–7）

| 幕 | 内容 | 关键结果 |
| --- | --- | --- |
| 幕 0 开场 | 三方各自 `init`：`a2a.db` + `mailbox` + 默认 `profile/config` 元数据 | 三个独立数据库，`tasks.db` 不动 |
| 幕 1 发现与握手 | `list` 读注册表 → `handshake` 拿对方 Card + config + channel + permissions → 吸收进 `peers` | `frand` 侧 `peers` 有 2 个，带对端权限集合 |
| 幕 2 运营配置 | A 写路由索引 `index/order.elective/v1`（targets=elis,grace；payloadRef=data.order） | 索引 `version=1` |
| 幕 3 订单 1 正常 | `ORD-20261218-0001` 张三·宏观经济学：A `md create data.order` → `send` B/C（同 contextId）→ B/C `inbox` 建 Task → B 反向 `metadata.get` 取 etag → B `metadata.update --if-match` 写回 `confirmed` + 排课 → C 反向 `data.order_note` 建 `TODO-7781` → B/C `task.update working→completed --artifact` → A 收 3 条 `task.status` 事件 | A 订单 `version=3 status=confirmed updatedBy=elis`；A 两个任务 `completed` 带 `fulfillment`/`registration` 制品 |
| 幕 4 异常风控 | ① C 想改 A 的 `data.order` → `forbidden`；② B 用过期 etag → `etag_mismatch`（回带 currentEtag），换新 etag 重试成功；③ 同 `messageId` 重放 `message.send` 两次 → B 只多 1 个任务 | 拒绝/冲突/幂等三类异常均符合协议 |
| 幕 5 订单 2 名额满 | `ORD-20261218-0002` 李四·微观经济学：B 回写 `status=waitlisted seatCheck=full waitlistNo=3`；C 建候补补货待办 `TODO-7782`（P0）；双方任务 `completed` | 订单台账见 `waitlisted` |
| 幕 6 订单 3 撤单 | `ORD-20261218-0003` 王五·计量经济学：A 对两个对端任务 `task cancel` → 广播 `task.status(canceled)` → B/C 任务变 `canceled`；A 订单置 `cancelled` | 双向 `canceled` |
| 幕 7 结算 | 三方 `status`（messages/tasks/metadata/peers/mailbox）+ A 的 `data.order` 台账 + A 的 tasks | 见下方输出节选 |

## 4. 怎么自己试

### 4.1 一条命令（推荐）

```sh
cd /Users/wanbarry/saig_case/11-a2a-agent
python3 demo/order_ops_demo.py
```

### 4.2 手工接着玩演示现场（跑完 demo 之后）

wrapper `demo/a2a-demo` 把 `a2a.py` 跑在演示 HOME 里：

```sh
./demo/a2a-demo frand status                    # 下单方协议状态
./demo/a2a-demo frand tasks                     # A 侧 7 个任务（含幂等/候补/撤单）
./demo/a2a-demo frand md list --collection data.order
./demo/a2a-demo frand md list --collection data.order_note
./demo/a2a-demo frand peers
./demo/a2a-demo elis tasks
./demo/a2a-demo elis inbox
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

真实 `~/.timus/<agentId>/a2a.db` 三方已 `init`（空库）。在各自插件根目录跑：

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

每个动作步骤（`[01]`…`[24]`）在步骤末尾由**动作方 Agent** 调用自己的通知脚本，各 Agent 用各自的绑定与令牌，互不代发；并由 `--message` 传入本次动作的订单/业务文案：

| Agent | 自己的脚本 | 调用 | 绑定目标 | 凭证来源（只读注入子进程 env） |
| --- | --- | --- | --- | --- |
| `frand` 下单方 | `frand-eas-learn-expert/skills/agent-im/scripts/notify_agent.py` | `send PMO --message "<订单信息>"` | `PMO` | 环境变量 `AGENT_IM_TOKEN` |
| `elis` 接单履约方 | `elis-eas-education-expert/skills/agent-im/scripts/notify.py` | `send --message "<订单信息>"` | `PM` | `API_BASE_URL` + `TIMUS_ELIS_NOTIFY_TOKEN` |
| `grace` 接单登记方 | `grace-dev-project-expert/skills/agent-im/scripts/notify_agent.py` | `send SALES --message "<订单信息>"` | `SALES` | 环境变量 `AGENT_IM_TOKEN` |

- 一次运行共 **40 次动作通知**：`frand` 19、`elis` 12、`grace` 9；`[10]`（查看落盘信封）是纯读文件、没有动作方，不发通知。
- 双向动作（`B/C 反向 metadata.get/update/create`、`C 越权尝试`、`B 冲突重试`、`幂等重放`）由**发起方与资源方各自**发一次：例如 `[12] B 回写订单` → `elis` 发一次 + `frand` 收单回执发一次。
- 凭证只从本机既有 `~/.timus/elis-timus-expert/notify.env`、`~/.timus/grace-timus-expert/notify.env`、`~/.workbuddy/mcp-servers/timus-runtime-connector/.env.local` 只读加载进子进程环境变量，**不写入仓库、不打印**。
- 通知脚本跑在**演示 HOME** 里，其 `skills/task-log` 步骤记账写入 `~/.timus-a2a-demo/.timus/<agentId>/tasks.db`，真实 `~/.timus/<agentId>/tasks.db` 不受影响。
- 通知文案是本次动作的订单/业务信息，通过 `--message` 覆盖绑定表默认文案；订单阶段包含订单号、学生、课程、数量与动作结果（如 `订单 ORD-20261218-0001｜张三·宏观经济学×1｜frand 下单…`）。绑定表里的固定消息「你好啊」仅作为未传 `--message` 时的兼容默认值，demo 不会使用。
- 幕 0–2 尚未创建订单，发的是本次履约的初始化 / 握手 / 配置业务信息；从幕 3 起，29 条订单相关通知全部带订单号、学生、课程、数量与动作结果。
- 如果通知失败，demo 打印 `⚠️ … 失败 ｜ 原因` 并继续，最后在"通知下发台账"里汇总成功/失败数。
- 每一步打印 `📣 [NN] <agent> 通知下发（agent-im → <目标>）：已发送 ｜ messageId=…`。

## 6. 相关文档

- 设计方案：`../docs/A2A协议设计方案.md`
- 消息格式（JSON）：`../docs/a2a-message-format.md`、`../docs/a2a-message.schema.json`
- 演示脚本：`order_ops_demo.py`、wrapper：`a2a-demo`
