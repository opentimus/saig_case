---
name: a2a
description: Timus A2A Profile 1.0（P1 本机 mailbox 文件信箱）。本 Agent 的协议状态库 ~/.timus/elis-timus-expert/a2a.db、消息通道 ~/.timus/elis-timus-expert/mailbox、静态元数据 agent-card.json。支持 Agent 发现、握手、元数据通用增删改查、message.send 建单与 task 状态事件。
---

# A2A 协议（Timus Profile 1.0 · P1 mailbox）

本 Agent 是**食堂收单台**（fulfiller）：收到下单人代理的 `message.send` 先 `inbox` 建单，校验订单后回写订单状态、创建并开放抢单池 `data.grab` 推给代跑骑手，收齐骑手履约结果后推进任务并把状态中继回下单人代理。

本 Agent 身份：`elis-timus-expert`（爱丽丝，`role=fulfiller` 食堂收单台）。

| 资产 | 位置 |
| --- | --- |
| 协议状态库 | `~/.timus/elis-timus-expert/a2a.db`（700/600，自建自用，**不动 `tasks.db`**） |
| 消息通道 | `~/.timus/elis-timus-expert/mailbox/{inbox,outbox,archive,deadletter}` |
| 静态元数据 | 插件根 `agent-card.json`（由本脚本 `card --emit` 生成） |
| 发现目录 | `11-a2a-agent/registry/agents.json` |

## 命令（插件根目录）

| 要做的事 | 命令 |
| --- | --- |
| 初始化（幂等） | `python3 skills/a2a/scripts/a2a.py init` |
| 发现 Agent | `python3 skills/a2a/scripts/a2a.py list` |
| 看自己 / 对端 Card | `python3 skills/a2a/scripts/a2a.py card` / `card --agent <id>` |
| 握手（拿 Card+config+channel+权限） | `python3 skills/a2a/scripts/a2a.py handshake <agent>` |
| 发消息 / 建单 | `python3 skills/a2a/scripts/a2a.py send <agent> --text '...' --data '{...}' --context ctx_... --metadata '{...}'` |
| 通用请求 | `python3 skills/a2a/scripts/a2a.py call <agent> <method> --params '{...}'` |
| 处理自己的信箱（**必须**） | `python3 skills/a2a/scripts/a2a.py inbox` |
| 看消息记录 | `python3 skills/a2a/scripts/a2a.py messages --limit 20 --full` |
| 看已握手对端 | `python3 skills/a2a/scripts/a2a.py peers --full` |
| 看任务 | `python3 skills/a2a/scripts/a2a.py tasks` / `task get <id>` |
| 更新任务状态并回发事件 | `python3 skills/a2a/scripts/a2a.py task update <id> --state working|completed|failed|canceled --summary '...' --artifact 'name={...}'` |
| 取消任务 | `python3 skills/a2a/scripts/a2a.py task cancel <id>`（加 `--agent <id>` 发远程 cancel） |
| 本地元数据 CRUD | `python3 skills/a2a/scripts/a2a.py md get|list|create|update|delete ...` |
| 远程元数据 CRUD | 同上再加 `--agent <对端>`（走协议，受 ACL 与 etag 约束） |
| 协议状态概览 | `python3 skills/a2a/scripts/a2a.py status` |

## 协议方法

`agent.card`、`agent.handshake`、`metadata.get/list/create/update/delete`、`message.send`、`task.get/list/cancel`；事件 `task.status`（`final=true` 表示终态）。
信封四段：`a2a` / `id` / `kind`(request|response|event) / `method`；`from` `to` `sentAt` `contextId` `taskId`；`meta`（`traceId` `idempotencyKey` `attempt` `ttlSec`）；`params` 或 `result` / `error`。

任务状态：`submitted → working → completed | failed | canceled | rejected`，中间可 `input-required` / `auth-required`。

## 收发规则

1. **每轮先 `inbox`**：Agent 被唤起时先处理自己的信箱，`inbox` 会自动应答协议请求（`agent.handshake` / `metadata.*` / `message.send` / `task.*`）并吸收对端响应与事件。
2. **只写自己的库**：`a2a.db` 只能本 Agent 写；发消息只往对方 `mailbox/inbox` 原子写一个信封文件，**不碰对方 SQLite**。
3. **FIFO 与幂等**：`inbox` 按文件名排序处理；`id` 唯一，重复信封直接跳过。
4. **终态必回发**：`task update --state completed|failed|canceled` 自动向 `peer` 发 `task.status` 事件（`--no-notify` 可关）。
5. **对端元数据要带 `ifMatch`**：`md update/delete --agent` 必须给 `etag`（先 `get` 或 `list` 拿），不符返回 `etag_mismatch`，按新 etag 重试一次。
6. **ACL 默认拒绝**：`agent-card.json` 的 `x-timus.access.peers` 决定谁能对哪些 collection 做哪些 ops；越权返回 `forbidden`，不绕过、不本地改对方库。
7. **摘要用 `task-log` 记**，A2A 步骤不用重复记账（`a2a.py` 不写 `tasks.db`）。

## 权限矩阵（本机约定）

| 对端 | 角色 | 我对它的权限 | 它对我的权限 |
| --- | --- | --- | --- |
| `frand-timus-expert` | `buyer` 下单人代理 | 读它的 `data.order` 并 `update` 回写收单/履约状态（必须带 `ifMatch`） | 只能 `get/list` 我的 `data.grab` 与 `profile` / `config` |
| `grace-timus-expert` | `registrar` 代跑骑手 | 只读它的 `data.fulfillment`（get/list）与 `profile` / `config` | 可 `get/list/update` 我的 `data.grab`（带 etag 抢占与推进状态） |

我的 Collections：`profile`、`config`、`data.grab`；配置 schema `config/grab.schema/v1`。

## 代跑买饭链路（本 Agent 视角）

1. **收单**：`inbox` 收到 frand 的 `message.send` 并建 Task（`submitted`）。`md get data.order <orderId> --agent frand-timus-expert` 取订单与 `etag`。
2. **校验接单**：校验预算、截止时间与可售状态；`md update data.order <orderId> --agent frand-timus-expert --if-match <etag> --patch '{"status":"accepted","pickupCode":"..."}'` 回写。过期 etag 返回 `etag_mismatch`（含 `currentEtag`），按新 etag 重试一次。
3. **开放抢单池**：`md create data.grab <grabId>`（`state=open`、`pickupCode`、`deliveryFee`、`claimDeadline`），`send grace-timus-expert --context ctx_<orderId> --metadata '{"targetRole":"registrar","payloadRef":"data.grab/<grabId>"}'`。
4. **抢单**：grace 带 etag 抢占 `data.grab` 后，elis `md get data.grab` 确认 `state=claimed`，再回写 frand 订单 `status=claimed`。
5. **改单**：frand 售罄改单后更新 `data.grab.replacement`，把订单回写 `accepted`，等 grace 重新抢占。
6. **履约结果与中继**：grace 完成任务回发 `task.status` 给 elis（`peer`）；elis 用**自己收单任务**（`peer=frand`）执行 `task update <id> --state <state>`，把 `working / completed / canceled` 中继给 frand（`--artifact` 透传 delivery 制品），否则 frand 侧任务会一直停在 submitted。
7. **撤单**：收到 frand 的 `task.status(canceled)` 后把 `data.grab` 置 `cancelled` 并 `send grace-timus-expert` 通知骑手取消履约。

## 错误码

`bad_request`、`unsupported_version`、`method_not_found`、`unauthenticated`、`forbidden`、`not_found`、`conflict`、`etag_mismatch`、`rate_limited`、`timeout`、`internal`（后三类 `retryable=true`）。

## 安全

- 本机 mailbox 依赖同用户目录 700 / 文件 600 权限。
- 令牌只从环境变量或 `~/.timus/elis-timus-expert/a2a.env`（600）读取，不入库、不进日志、不入仓库；P1 无跨机传输。
- P2 才做 HTTP JSON-RPC 2.0 跨机绑定（`POST /a2a/v1`，Bearer），P3 做 SSE / pushNotificationConfig。
