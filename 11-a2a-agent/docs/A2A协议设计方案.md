# Timus A2A 协议设计方案（Profile 1.0）

> 适用于 `11-a2a-agent`：三个 Agent 插件 `frand-eas-learn-expert`（下单方）、`elis-eas-education-expert`（接单履约方）、`grace-dev-project-expert`（接单登记方）。
> 参考开放 A2A 协议（Agent Card / Message / Part / Task / TaskStatus / Artifact），并补充本项目的三层资产约定（数据库、消息通道、元数据）。

## 1. 结论先行

| 决策 | 结论 |
| --- | --- |
| 协议状态库 | 另建 `~/.timus/<agentId>/a2a.db`，**不动既有 `tasks.db`** |
| P1 传输绑定 | 只做本机 `mailbox` 文件信箱（离线、存储转发、可跑通订单） |
| 角色与身份 | 三个插件**重构为独立 Agent 身份**：`frand`=下单方 buyer、`elis`=接单履约方 fulfiller、`grace`=接单登记方 registrar |
| 元数据 | 静态 Card（`agent-card.json`）+ 动态资源 `a2a://<agentId>/<collection>/<key>`，通用 CRUD 带 etag 乐观锁 |
| 互通 | 同一套协议、同一套方法，**双向对等**：A 能对 B/C 增删改查，B/C 也能对 A 增删改查（ACL 控制） |
| 发现 | `registry/agents.json` 本机目录；`agent.list` 读注册表，`agent.card` 读各插件 `agent-card.json` |

## 2. 现状与约束

1. **无常驻服务**：三个 Agent 是插件（`.codebuddy-plugin/plugin.json` + `agents/*.md` + `skills/*`），由宿主按需唤起，没有监听端口 → 通道必须持久化、支持离线存储转发。
2. **已有每 Agent 独立 SQLite**：`~/.timus/<agentId>/tasks.db`（`skills/task-log`，700/600），被 `16-daily-report` 的 `diary/render.py`、`poster.py` 直接读取 → **schema 与路径都不动**。
3. **已有 `skills/agent-im`**：只向飞书会话发固定文案（`thirdImMsg/send`）→ 保留为“人可见通知适配器”，不承担协议语义。
4. **纯标准库**（Python ≥ 3.9），无第三方依赖；令牌只在环境变量 / `~/.timus/<agent>/*.env`（600）中，不入库、不进日志、不入仓库。
5. **不改既有行为**：`task-log`、`agent-im` 原样保留；新增 `skills/a2a` 与 `agent-card.json`。

## 3. 总体架构

```
L3 传输绑定    mailbox（P1 本机文件信箱） | jsonrpc HTTP（P2 跨机） | timus-im（仅人可见通知）
                    │
L2 协议        Timus A2A Profile 1.0 —— request / response / event 三类信封
               agent.list/card/handshake · metadata.get/list/create/update/delete
               message.send · task.get/list/cancel · 事件 task.status
                    │
L1 资产       每 Agent 一份：
               ├─ 数据库   ~/.timus/<agentId>/a2a.db（协议状态）
               │           ~/.timus/<agentId>/tasks.db（既有任务日志，不改）
               ├─ 消息通道 ~/.timus/<agentId>/mailbox/{inbox,outbox,archive,deadletter}
               └─ 元数据   agent-card.json（静态）+ a2a.db.metadata（动态资源）
```

### 3.1 每 Agent 的三类资产

| 资产 | 内容 | 位置 |
| --- | --- | --- |
| 数据库 | `metadata`、`peers`、`messages`、`a2a_tasks` | `~/.timus/<agentId>/a2a.db` |
| 消息通道 | 逻辑 `channelId=mailbox`，`mode=file`，address `mailbox://<agentId>/inbox` | `~/.timus/<agentId>/mailbox/` |
| 元数据 | 静态 Agent Card（skills/capabilities/securitySchemes/`x-timus`）；动态资源 URI `a2a://<agentId>/<collection>/<key>` | 插件根 `agent-card.json`；`a2a.db` 的 `metadata` 表 |

`collection` 约定：

| collection | 用途 | 写者 |
| --- | --- | --- |
| `profile` | 身份（`identity`、`bootstrap`） | 本 Agent |
| `config` | 初始化数据 / 字段 schema（如 `order.schema/v1`、`fulfill.schema/v1`、`register.schema/v1`） | 本 Agent |
| `index` | 路由索引（A 的 `order.elective/v1`：targets + payloadRef） | 仅 A |
| `channel` | 通道描述（`mailbox`） | 本 Agent |
| `data.order` | 订单资源（A 名下，key=orderId） | A 创建；B 可带 etag 更新；C 只读 |
| `data.order_note` | 订单备注（C 创建，key=`<orderId>-grace`） | C |
| `data.fulfillment` | 履约资源（B 名下） | B |
| `data.registration` | 登记资源（C 名下） | C |

### 3.2 协议方法

| 本协议方法 | 作用 | 开放 A2A 对应 |
| --- | --- | --- |
| `agent.list` | 从注册表发现 Agent（CLI `list`） | 注册表/目录 |
| `agent.card` | 取 Agent Card（CLI `card [--agent]`） | `GET /.well-known/agent-card.json` |
| `agent.handshake` | 一次拿回 Card + config + channel + permissions | 多次 GetCard + 扩展 |
| `metadata.get` / `list` / `create` / `update` / `delete` | 通用元数据 CRUD（含 index/config/data.*） | `x-timus/metadata.*` 扩展 |
| `message.send` | 发送 Message，创建/续接 Task | `SendMessage` |
| `task.get` / `list` / `cancel` | 查询 / 列表 / 取消 | `GetTask` / `ListTasks` / `CancelTask` |
| 事件 `task.status` | 异步状态推送（替代 SSE） | `SendStreamingMessage` / pushNotificationConfig |

任务状态机：

```
submitted → working → completed | failed | canceled | rejected
                ↘ input-required / auth-required ↗ working
```

`final=true` 的 state 为 `completed / failed / canceled / rejected`。收件后 Task 建为 `submitted`；处理方用 `task update` 推进状态，终态自动向 `peer` 发 `task.status` 事件。既有 `tasks.db` 不自动写：摘要仍由 Agent 用 `task_log.py` 记（A2A 不写 `tasks.db`，也不改其 schema）。

### 3.3 数据模型（`a2a.db`）

```sql
CREATE TABLE metadata (
  collection TEXT NOT NULL, key TEXT NOT NULL,
  value_json TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, etag TEXT NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT NOT NULL,
  PRIMARY KEY (collection, key)
);
CREATE TABLE peers (
  agent_id TEXT PRIMARY KEY, card_json TEXT NOT NULL, config_json TEXT, channel_json TEXT,
  permissions_json TEXT, etag TEXT, fetched_at TEXT NOT NULL
);
CREATE TABLE messages (
  id TEXT PRIMARY KEY, direction TEXT NOT NULL CHECK(direction IN ('in','out')),
  from_agent TEXT NOT NULL, to_agent TEXT NOT NULL, context_id TEXT, task_id TEXT,
  method TEXT NOT NULL, kind TEXT NOT NULL, envelope_json TEXT NOT NULL, state TEXT NOT NULL,
  created_at TEXT NOT NULL, processed_at TEXT, error_json TEXT, response_json TEXT
);
CREATE TABLE a2a_tasks (
  id TEXT PRIMARY KEY, context_id TEXT, peer TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('client','server')), state TEXT NOT NULL,
  status_json TEXT, artifacts_json TEXT, history_json TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, source_message_id TEXT
);
```

### 3.4 目录结构

```
~/.timus/<agentId>/
  tasks.db                  # 已有，任务日志，schema 不动
  a2a.db                    # 新增，协议状态（700/600，首次运行自动建）
  notify.env                # 已有凭证（600）
  a2a.env                   # P2 跨机令牌（600，P1 不需要）
  mailbox/{inbox,outbox,archive,deadletter}/   # 700/600

11-a2a-agent/
  registry/agents.json      # 本机发现目录
  docs/A2A协议设计方案.md
  docs/a2a-message-format.md
  docs/a2a-message.schema.json
  <plugin>/agent-card.json  # 每 Agent 静态元数据（a2a.py card --emit 生成）
  <plugin>/skills/a2a/SKILL.md
  <plugin>/skills/a2a/scripts/a2a.py
```

## 4. 传输绑定与投递语义

### 4.1 `mailbox`（P1）

- 发送方：`_deliver` 先在**自己的** `mailbox/outbox/<id>.json` 留一份，再原子写对端 `~/.timus/<to>/mailbox/inbox/<id>.json`（`tmp` + `os.replace`，权限 600）。**不写对方 SQLite**。
- 收件方：`a2a.py inbox` 按文件名（ULID，时序有序）逐个处理 inbox 信封，处理后移入 `archive/`；不可解析/版本不符/收件人不符/未知 kind → `deadletter/`（带 `.reason.json`）。
- 应答：`request` 处理完自动生成 `response` 信封回投 `from` 的 inbox；`response` 被吸收后更新 `messages`（`acked` / `failed`）并归档 outbox 原文件；`event` 直接吸收。
- 离线支持：消息持久化在 inbox，Agent 被唤起时 `inbox` 一次排空即可。

### 4.2 幂等与重试

- 信封 `id` 是主键（`messages.id`）：重复投递直接跳过（返回 `duplicate`）。
- `message.send` 以 `message.messageId` 去重（`a2a_tasks.source_message_id`）：同一 messageId 重发返回原 Task，不重复建单。
- `meta.idempotencyKey`、`meta.attempt`、`meta.ttlSec` 预留给 P2 重试；`meta.traceId` 原样回带在响应里，贯穿全链路。
- 可重试错误：`rate_limited`、`timeout`、`internal`（`retryable=true`）。

### 4.3 P2 / P3（预留）

- **P2 jsonrpc**：`POST /a2a/v1`，JSON-RPC 2.0 包装同一套 `method/params/result/error`，跨机 Bearer 令牌（`~/.timus/<agent>/a2a.env` 600，`A2A_TOKEN` 环境变量优先），`AgentCard.supportedInterfaces[].protocolBinding = "JSONRPC"`。
- **P3**：SSE 流 / `pushNotificationConfig`（当前 `task.status` 事件是其等价物）。

## 5. 安全

- **ACL**：`agent-card.json` 的 `x-timus.access = {default: deny, peers: {<agentId>: {collections: {<pattern>: [ops]} | [..]}}}`。收件时按 `from` 做校验；`metadata.*` 无权限返回 `forbidden`（错误里含 collection 与 op），不泄露资源是否存在。
- **乐观锁**：对端修改/删除已有资源必须带 `ifMatch`（etag），缺失返回 `bad_request`（带 `currentEtag`），不符返回 `etag_mismatch`（带 `currentEtag`/`currentVersion`）。`patch` 是浅合并（仅对象资源）；`value` 是整体替换。
- **本机**：`~/.timus/<agent>` 700、db 与信封 600；`mailbox` 同用户可读写，依赖 OS 权限。
- **跨机（P2）**：Bearer 令牌只来自环境/`a2a.env`，不入库不出现在信封与日志。
- **默认拒绝**：peers 未列出 = 全部拒绝；`agent.card` 是公开静态元数据，不需要授权。

### 5.1 权限矩阵（当前实现）

| 资源所有者 | 访问者 | collection | 允许 ops |
| --- | --- | --- | --- |
| `frand-timus-expert` | `elis-timus-expert` | `data.order` | get, list, update |
| `frand-timus-expert` | `elis-timus-expert` | `data.order_note` | get, list |
| `frand-timus-expert` | `grace-timus-expert` | `data.order` | get, list |
| `frand-timus-expert` | `grace-timus-expert` | `data.order_note` | get, list, create, update, delete |
| `elis-timus-expert` | `frand-timus-expert` | `data.fulfillment` | get, list, create, update |
| `elis-timus-expert` | 两方 | `profile`, `config`, `index` | get, list |
| `grace-timus-expert` | `frand-timus-expert` | `data.registration` | get, list, create, update |
| `grace-timus-expert` | 两方 | `profile`, `config`, `index` | get, list |

## 6. 订单示例（端到端）

角色：**A = `frand-timus-expert`**（下单方 buyer）· **B = `elis-timus-expert`**（接单履约方 fulfiller）· **C = `grace-timus-expert`**（接单登记方 registrar）。
订单：`ORD-20261218-0001`，学生「张三」选修《宏观经济学》1 份，`contextId = ctx_ORD-20261218-0001`。

| 步 | 谁 | 动作（命令 / 协议） | 结果 |
| --- | --- | --- | --- |
| 0 | 三方 | `a2a.py init` | 建 `a2a.db`、`mailbox/*`，种入 `profile`/`config`/`channel` |
| 1 | A | `a2a.py list` | 从 `registry/agents.json` 发现 B、C |
| 2 | A | `handshake elis-timus-expert`、`handshake grace-timus-expert` → B/C `inbox` 应答 → A `inbox` | A 的 `peers` 记下 B/C 的 Card、config、channel、permissions |
| 3 | A | `md create index order.elective/v1 --value '{"targets":[B..,C..],"payloadRef":"data.order"}'` | 路由索引 |
| 4 | A | `md create data.order ORD-... --value '{...status:"created"}'` | 订单资源 v1 |
| 5 | A | 按索引 `send B --context ctx_... --data {...} --metadata '{"targetRole":"fulfiller","payloadRef":"data.order/ORD-..."}'`；同样 `send C` | 两封 `message.send` 落到 B、C 的 inbox |
| 6 | B、C | `inbox` | 各建 Task（`submitted`），自动回响应带 `taskId` |
| 7 | A | `inbox` | 吸收两份响应，`a2a_tasks` 记下两个 client 侧任务 |
| 8 | B | `md get data.order ORD-... --agent frand-timus-expert` | 拿到资源与 `etag`；`inbox` 后在 `messages --full` 可看响应 |
| 9 | B | `md update ... --agent frand-timus-expert --if-match <etag> --patch '{"status":"confirmed","seatCheck":"ok","allocations":[...]}'` | A 名下订单 version 2；错误 etag → `etag_mismatch`；无权限 → `forbidden` |
| 10 | C | `md list --collection data.order --agent frand-timus-expert`；`md create data.order_note ORD-...-grace --agent frand-timus-expert --value '{"todoId":"TODO-7781",...}'` | A 名下出现备注资源 |
| 11 | C | `md update`/`md delete` 备注（带 `ifMatch`） | C 具备备注的 create/update/delete 权限 |
| 12 | B、C | `task update <id> --state working --summary '...'`；`--state completed --summary '...' --artifact 'fulfillment={...}'` | 终态自动发 `task.status` 事件（`final=true`） |
| 13 | A | `inbox` | 吸收事件，A 的两个任务变 `completed`，带 `artifacts` 与 `history` |
| 14 | A | `task cancel <id>` 或 `task cancel <id> --agent B` | 本地取消并广播 `canceled`，或向 B 发 `task.cancel` |

兜底：A 也可 `call B task.get --params '{"id":"tsk_..."}'` / `call B task.list --params '{}'` 主动轮询；取消用 `task.cancel`。

## 7. 落地形态

| 位置 | 内容 |
| --- | --- |
| `<plugin>/skills/a2a/scripts/a2a.py` | 每插件一份自包含运行时（`AGENT` 常量固化，三份只有身份/权限/初始资源配置不同） |
| `<plugin>/skills/a2a/SKILL.md` | 技能说明：命令、方法、权限矩阵、收发规则、错误码 |
| `<plugin>/agent-card.json` | 静态 Agent Card（`card --emit` 重新生成） |
| `<plugin>/.codebuddy-plugin/plugin.json` | `skills` 增加 `./skills/a2a`；新增 `x-a2a` 段（agentId/role/protocolVersion/card/channel） |
| `<plugin>/agents/*.md`、`<plugin>/README.md` | 增加「A2A 协议」小节：每轮先 `inbox`；角色职责；终态回发；etag/ACL 规则 |
| `11-a2a-agent/registry/agents.json` | 本机发现目录（agentId / plugin / role / card / channel / capabilities） |
| `11-a2a-agent/docs/` | 本方案、消息格式、JSON Schema |

### 7.1 CLI 速查（插件根目录，`a2a.py` 省略路径）

```
init | list | card [--agent ID] [--emit] | handshake <agent>
send <agent> [--text T] [--data JSON] [--context C] [--task T] [--metadata JSON]
call <agent> <method> [--params JSON] [--context C] [--task T]
inbox | messages [--direction in|out] [--limit N] [--full] | peers [--full] | status
tasks [--state S] [--role client|server] [--limit N] | task get <id>
task update <id> --state S [--summary TEXT] [--artifact NAME=JSON]... [--no-notify]
task cancel <id> [--agent ID] [--no-notify]
md get|list|create|update|delete [--agent ID] [--if-match ETAG] [--patch JSON] [--value JSON]
```

### 7.2 分阶段

- **P1（本次已实现）**：本机 `mailbox` + 元数据通用 CRUD + `message.send` + task 状态机 + `task.status` 事件 + ACL + etag 乐观锁。
- **P2**：HTTP JSON-RPC 2.0 跨机绑定（`POST /a2a/v1`，Bearer，`~/.timus/<agent>/a2a.env`），同一信封语义。
- **P3**：SSE 流式 / `pushNotificationConfig` 回调 URL；`timus-im` 适配器只负责把终态事件推给人看。

## 8. 测试

每个插件的 `tests/test_a2a.py` 用临时 `HOME` + 临时注册表（`TIMUS_A2A_REGISTRY`）跑通：

1. 初始化与隔离：`a2a.db`、`mailbox/*` 权限 700/600，只创建自己的目录。
2. 发现与握手：`list` 见三方；`handshake` → `inbox` → `peers` 有对端 Card/config/permissions。
3. 元数据 CRUD + 乐观锁：create/get/list/update(patch)/delete，错 etag → `etag_mismatch`，缺 ifMatch → `bad_request`。
4. 订单链路：A 配索引、建订单、`send` 给 B/C；B/C 建 Task；B 反向 `md update --agent A`；C 反向 `md create data.order_note --agent A`；ACL 越权 `forbidden`。
5. 终态事件：B/C `task update --state completed --artifact ...` → A `inbox` 后任务 `completed` 且带制品。
6. 幂等：同一信封重复进 inbox 不重复处理；同一 `messageId` 重发 `message.send` 不重复建单。
