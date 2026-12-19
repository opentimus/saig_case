---
name: a2a
description: Timus A2A Profile 1.0（P1 本机 mailbox 文件信箱）。本 Agent 的协议状态库 ~/.timus/frand-timus-expert/a2a.db、消息通道 ~/.timus/frand-timus-expert/mailbox、静态元数据 agent-card.json。支持 Agent 发现、握手、元数据通用增删改查、message.send 建单与 task 状态事件。
---

# A2A 协议（Timus Profile 1.0 · P1 mailbox）

本 Agent 是**下单人代理**（buyer）：用户要代跑买饭时，先配置 `index` 路由索引，再按索引向食堂收单台 `message.send`，跟踪收单、抢单与履约直到验收结算。

本 Agent 身份：`frand-timus-expert`（弗兰德，`role=buyer` 下单人代理）。

| 资产 | 位置 |
| --- | --- |
| 协议状态库 | `~/.timus/frand-timus-expert/a2a.db`（700/600，自建自用，**不动 `tasks.db`**） |
| 消息通道 | `~/.timus/frand-timus-expert/mailbox/{inbox,outbox,archive,deadletter}` |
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
| `elis-timus-expert` | `fulfiller` 食堂收单台 | 读它的 `data.grab`（get/list）与 `profile` / `config` | 可 `get/list/update` 我的 `data.order`（回写 `accepted/claimed/delivered` 等状态，必须带 `ifMatch`） |
| `grace-timus-expert` | `registrar` 代跑骑手 | 读它的 `data.fulfillment`（get/list）与 `profile` / `config` | 只能 `get/list` 我的 `data.order`（只读订单，不能写） |

我的 Collections：`profile`、`config`、`index`、`data.order`；路由索引 `index/order.lunch/v1`（targets=elis,grace；payloadRef=`data.order`）。

## 代跑买饭链路（本 Agent 视角）

1. **发现与握手**：`list` → `handshake elis-timus-expert` / `handshake grace-timus-expert` → `inbox` 吸收 Card / config / channel / 权限进 `peers`。
2. **配置索引**：`md create index order.lunch/v1 --value '{"targets":[elis,grace],"payloadRef":"data.order"}'`。
3. **下单**：`md create data.order <orderId>` 写午餐订单（`customer / canteen / menu / budget / deadline / status=created`），`send elis-timus-expert --context ctx_<orderId>` 推送订单数据。
4. **跟踪**：elis 校验后带 etag 回写我的订单 `status=accepted` 并开放抢单池 `data.grab` 推给 grace；grace 抢单后 elis 把订单推进到 `claimed`；`inbox` 持续吸收 elis 中继的 `task.status`。
5. **改单 / 撤单**：售罄时用户确认替换菜品 → `md update data.order --if-match <etag>` → 同一 `contextId` 重发消息给 elis 与 grace；撤单用 `task cancel <elis 收单任务 id>` 广播 `task.status(canceled)`，elis 关池并通知 grace 取消。
6. **验收**：`md get data.fulfillment <key> --agent grace-timus-expert` 读凭证，确认送达后回写订单 `status=completed`。

## 错误码

`bad_request`、`unsupported_version`、`method_not_found`、`unauthenticated`、`forbidden`、`not_found`、`conflict`、`etag_mismatch`、`rate_limited`、`timeout`、`internal`（后三类 `retryable=true`）。

## 安全

- 本机 mailbox 依赖同用户目录 700 / 文件 600 权限。
- 令牌只从环境变量或 `~/.timus/frand-timus-expert/a2a.env`（600）读取，不入库、不进日志、不入仓库；P1 无跨机传输。
- P2 才做 HTTP JSON-RPC 2.0 跨机绑定（`POST /a2a/v1`，Bearer），P3 做 SSE / pushNotificationConfig。
