# Timus A2A 消息格式（JSON）· Profile 1.0

> 配套 `docs/A2A协议设计方案.md`。本文件定义 **信封 Envelope**、**AgentCard**、**Message / Part**、**Task / TaskStatus / Artifact**、**MetadataResource**、**Error** 的字段与语义，并给出订单链路的真实 JSON 示例（示例值为演示数据）。
> 对齐开放 A2A 协议的 `AgentCard / Message / Part / Task / TaskStatus / Artifact`，方法名沿用 `SendMessage / GetTask / ListTasks / CancelTask` 的语义，绑定名扩展为 `TIMUS_MAILBOX`（P1）/ `JSONRPC`（P2），消息级扩展用 `urn:timus:a2a:*`。

## 0. 约定

| 项 | 约定 |
| --- | --- |
| 协议版本 | 每个信封顶层 `"a2a": "1.0"`；不匹配 → 错误 `unsupported_version` |
| 大小写 | 协议对象字段为 **camelCase**；`dict` 类值（`value` / `data`）由业务自定义，不强制 |
| ID | `msg_<ULID>` 信封 / `ctx_<...>` 上下文 / `tsk_<...>` 任务 / `trace_<...>` 链路 / `art_<...>` 制品；ULID 为 26 位 Crockford Base32，按时间有序 |
| 时间 | UTC ISO-8601 `YYYY-MM-DDTHH:MM:SSZ` |
| 方向 | `from` = 发送方 agentId，`to` = 接收方 agentId（即 `AGENT` 常量，不用中文名） |
| 版本与乐观锁 | `etag` 为弱校验器 `W/"<sha256 前 16 位>"`，随 `version` 递增；`version` 从 1 开始 |
| 未知字段 | 接收方必须忽略（前向兼容）；未知 `method` → `method_not_found`，未知 `kind` → 进 `deadletter` |
| 扩展 URI | `urn:timus:a2a:metadata:v1`（元数据 CRUD）、`urn:timus:a2a:order:v1`（订单业务数据） |
| JSON 编码 | UTF-8，`ensure_ascii=false`；落盘缩进 2 空格；`value_json` 入库时 `sort_keys=true` 紧凑格式 |

## 1. Envelope（所有报文统一外壳）

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `a2a` | string | 是 | 固定 `"1.0"` |
| `id` | string | 是 | `msg_<ULID>`，全局唯一；`messages.id` 主键，重复投递直接跳过 |
| `kind` | string | 是 | `"request"` / `"response"` / `"event"` |
| `method` | string | request/event 必填 | 见 §7 方法表；response 不带 |
| `from` | string | 是 | 发送方 agentId |
| `to` | string | 是 | 接收方 agentId |
| `sentAt` | string | 是 | UTC 时间戳 |
| `contextId` | string | 否 | 会话/订单上下文，跨多轮与多任务保持一致（如 `ctx_LUNCH-20261219-0001`） |
| `taskId` | string | 否 | 关联任务；`message.send` 首轮可不带，续接/查询/事件必带 |
| `replyTo` | string | response 必填 | 被应答的 request 的 `id` |
| `meta` | object | 是 | `traceId`（链路）、`idempotencyKey`（默认=信封 id）、`attempt`（默认 1）、`ttlSec`（默认 86400） |
| `params` | object | request/event 必填 | 方法入参；缺失或非对象 → `bad_request` |
| `result` | object | response 成功必填 | 方法返回值 |
| `error` | object | response 失败必填，与 `result` 互斥 | 见 §8 |

- **response**：必须带 `replyTo`、`meta.traceId`（原样回带）、成功带 `result` 或失败带 `error`，二者互斥。
- **event**：单向、不要求应答，自动入 `inbox` 后吸收。

### 1.1 request 示例（`agent.handshake`）

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SFCDJNMV9S97C5PBSC9PT",
  "kind": "request",
  "method": "agent.handshake",
  "from": "frand-timus-expert",
  "to": "elis-timus-expert",
  "sentAt": "2026-12-18T14:39:09Z",
  "meta": {
    "traceId": "trace_01MA4SFCDJBDG11SQXT1KRT636",
    "idempotencyKey": "msg_01MA4SFCDJNMV9S97C5PBSC9PT",
    "attempt": 1,
    "ttlSec": 86400
  },
  "params": {
    "want": ["card", "config", "channel", "permissions"]
  }
}
```

### 1.2 response 示例（成功，`agent.handshake` 返回 Task 的 `message.send` 响应）

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SFKM744PX62N2Q9M4XMAM",
  "kind": "response",
  "replyTo": "msg_01MA4SFKCNHCA2MC61B55HJA8M",
  "from": "elis-timus-expert",
  "to": "frand-timus-expert",
  "sentAt": "2026-12-18T14:39:17Z",
  "contextId": "ctx_LUNCH-20261219-0001",
  "meta": {
    "idempotencyKey": "msg_01MA4SFKM744PX62N2Q9M4XMAM",
    "traceId": "trace_01MA4SFKCPYRGX35FW14MB6N6W",
    "attempt": 1
  },
  "result": {
    "task": {
      "id": "tsk_01MA4SFKM4NW8GMQ3KFA16VXRP",
      "contextId": "ctx_LUNCH-20261219-0001",
      "status": {"state": "submitted", "timestamp": "2026-12-18T14:39:17Z"},
      "artifacts": [],
      "history": [
        {
          "messageId": "msg_01MA4SFKCNAZSBD4T46FPK8NGD",
          "contextId": "ctx_LUNCH-20261219-0001",
          "role": "user",
          "parts": [
            {"data": {"orderId": "LUNCH-20261219-0001", "customer": "张三", "canteen": "一食堂",
                      "menu": [{"name": "香辣鸡腿饭", "qty": 1}, {"name": "冰豆浆", "qty": 1}],
                      "budget": 28, "deadline": "12:20"},
             "mediaType": "application/json"},
            {"text": "代跑买饭订单 LUNCH-20261219-0001：请收单校验并开放抢单"}
          ],
          "metadata": {"targetRole": "fulfiller", "payloadRef": "data.order/LUNCH-20261219-0001"},
          "taskId": "tsk_01MA4SFKM4NW8GMQ3KFA16VXRP"
        }
      ]
    }
  }
}
```

### 1.3 response 示例（失败，`etag_mismatch`）

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SGGSGSZXCYMH801C6CC0G",
  "kind": "response",
  "replyTo": "msg_01MA4SGGNG1T488V1RWGD4YB87",
  "from": "frand-timus-expert",
  "to": "elis-timus-expert",
  "sentAt": "2026-12-18T14:39:46Z",
  "meta": {
    "idempotencyKey": "msg_01MA4SGGSGSZXCYMH801C6CC0G",
    "traceId": "trace_01MA4SGGNGK1RN8CG96RC9BSDR",
    "attempt": 1
  },
  "error": {
    "code": "etag_mismatch",
    "message": "etag 不匹配，资源已被修改",
    "retryable": false,
    "details": {"currentEtag": "W/\"2503423d6b17a202\"", "currentVersion": 1},
    "traceId": "trace_01MA4SGGNGK1RN8CG96RC9BSDR"
  }
}
```

### 1.4 event 示例（`task.status`，工作态）

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SHCBXJST97HJWPYFNQC74",
  "kind": "event",
  "method": "task.status",
  "from": "elis-timus-expert",
  "to": "frand-timus-expert",
  "sentAt": "2026-12-18T14:40:15Z",
  "contextId": "ctx_LUNCH-20261219-0001",
  "taskId": "tsk_01MA4SFKM4NW8GMQ3KFA16VXRP",
  "meta": {"traceId": "trace_01MA4SHCBXY2HG1QWYZY7PC806"},
  "params": {
    "taskId": "tsk_01MA4SFKM4NW8GMQ3KFA16VXRP",
    "state": "working",
    "final": false,
    "status": {
      "state": "working",
      "timestamp": "2026-12-18T14:40:15Z",
      "message": {
        "messageId": "msg_01MA4SHCBWE9ZPKAC01B5FS0FB",
        "role": "agent",
        "parts": [{"text": "已接收订单，校验名额中"}],
        "metadata": {"language": "zh-CN"}
      }
    },
    "artifacts": []
  }
}
```

终态事件额外带 `"final": true` 与 `artifacts`（见 §5.3）。

## 2. AgentCard（agent-card.json）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `name` | string | = agentId |
| `description` | string | 角色职责说明 |
| `version` | string | Card 版本（当前 `1.0.0`） |
| `provider` | object | `{organization:"Timus", name:"<中文显示名>"}` |
| `supportedInterfaces` | array | 每项 `{url, protocolBinding, protocolVersion}`；P1 `protocolBinding:"TIMUS_MAILBOX"`、`url:"mailbox://<agentId>/inbox"` |
| `capabilities` | object | `streaming` / `pushNotifications` / `stateTransitionHistory`（P1 均 true，事件通道等价） |
| `defaultInputModes` / `defaultOutputModes` | array | `["application/json","text/plain"]` |
| `skills` | array | 每项 `{id, name, description, tags[], examples[]?}` |
| `securitySchemes` | object | `bearer: {type:"http", scheme:"bearer", description}`（P2 用） |
| `x-timus` | object | 扩展：`agentId`、`displayName`、`role`、`roleName`、`plugin`、`agentCode`、`channel`、`storage`、`collections`、`access`、`extensions` |

`x-timus.channel`：`{channelId:"mailbox", mode:"file", address:"mailbox://<id>/inbox", path:"~/.timus/<id>/mailbox/inbox", delivery:"at-least-once", ack:"response", offline:true}`。
`x-timus.storage`：`{protocolDb:"~/.timus/<id>/a2a.db", taskLogDb:"~/.timus/<id>/tasks.db"}`。
`x-timus.access`：`{default:"deny", peers:{"<agentId>":{"collections":{"<collection或模式>":["get","list",...]}}}}`；collection 模式支持精确名、`"data.*"`（前缀 + 点）、`"*"`（全部）。

```json
{
  "name": "elis-timus-expert",
  "description": "食堂收单台（爱丽丝），A2A 代跑买饭流程中的收单履约方：接收下单人订单，校验预算与截止时间并回写 accepted，开放抢单池 data.grab 派单给骑手，并把骑手的履约进度中继回下单人；同时可按同一协议主动查询、修改下单方的订单元数据与任务。",
  "version": "1.0.0",
  "provider": {"organization": "Timus", "name": "爱丽丝"},
  "supportedInterfaces": [
    {"url": "mailbox://elis-timus-expert/inbox", "protocolBinding": "TIMUS_MAILBOX", "protocolVersion": "1.0"}
  ],
  "capabilities": {"streaming": true, "pushNotifications": true, "stateTransitionHistory": true},
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "text/plain"],
  "skills": [
    {"id": "order.accept", "name": "收单校验", "description": "接收订单，校验预算与截止时间，回写 data.order 状态并建 data.grab 抢单给骑手。", "tags": ["order", "accept"]},
    {"id": "order.dispatch", "name": "派单中继", "description": "把抢单任务推送骑手，并把骑手的 task.status 与履约制品中继回下单人。", "tags": ["order", "dispatch"]}
  ],
  "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "description": "P2 跨机 HTTP JSON-RPC 绑定使用；P1 本机 mailbox 依赖同用户 700/600 文件权限。"}},
  "x-timus": {
    "agentId": "elis-timus-expert", "displayName": "爱丽丝", "role": "fulfiller", "roleName": "食堂收单台",
    "plugin": "elis-eas-education-expert", "agentCode": "ELIS",
    "channel": {"channelId": "mailbox", "mode": "file", "address": "mailbox://elis-timus-expert/inbox", "path": "~/.timus/elis-timus-expert/mailbox/inbox", "delivery": "at-least-once", "ack": "response", "offline": true},
    "storage": {"protocolDb": "~/.timus/elis-timus-expert/a2a.db", "taskLogDb": "~/.timus/elis-timus-expert/tasks.db"},
    "collections": ["profile", "config", "data.grab"],
    "access": {"default": "deny", "peers": {
      "frand-timus-expert": {"collections": {"data.grab": ["get", "list"], "profile": ["get", "list"], "config": ["get", "list"]}},
      "grace-timus-expert": {"collections": {"data.grab": ["get", "list", "update"], "profile": ["get", "list"], "config": ["get", "list"]}}
    }},
    "extensions": ["urn:timus:a2a:metadata:v1", "urn:timus:a2a:order:v1"]
  }
}
```

## 3. Message 与 Part

### 3.1 Message

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `messageId` | string | 是 | 消息 ID；`message.send` 以其去重建单 |
| `contextId` | string | 是 | 上下文（首轮可由信封 `contextId` 补齐） |
| `taskId` | string | 否 | 由接收方创建后回填 |
| `role` | string | 是 | `"user"`（发起方/下单方）/ `"agent"`（应答方） |
| `parts` | array | 是 | 非空；Part 四选一，见 §3.2 |
| `metadata` | object | 否 | 业务路由信息，如 `{"targetRole":"fulfiller","payloadRef":"data.order/LUNCH-..."}` |
| `extensions` | array | 否 | 引用的扩展 URI |
| `referenceTaskIds` | array | 否 | 关联的其他任务 |

### 3.2 Part（四选一，其余字段可选）

| 变体 | 字段 | 说明 |
| --- | --- | --- |
| text | `{"text": "..."}` | 自然语言 |
| data | `{"data": {...}, "mediaType": "application/json"}` | 结构化 JSON（订单主要载体） |
| url | `{"url": "https://...", "mediaType": "...", "filename": "..."}` | 引用外部资源 |
| raw | `{"raw": "<base64>", "mediaType": "...", "filename": "..."}` | 内联二进制 |

Part 可带 `metadata`（任意对象）。约束：`parts` 非空，每个 part 至少含 `text` / `data` / `url` / `raw` 之一。

### 3.3 `message.send` 的 params

```json
{
  "message": {
    "messageId": "msg_01MA4SFKCNAZSBD4T46FPK8NGD",
    "contextId": "ctx_LUNCH-20261219-0001",
    "role": "user",
    "parts": [
      {"data": {"orderId": "LUNCH-20261219-0001", "customer": "张三", "canteen": "一食堂",
                "menu": [{"name": "香辣鸡腿饭", "qty": 1}, {"name": "冰豆浆", "qty": 1}],
                "budget": 28, "deadline": "12:20"},
       "mediaType": "application/json"},
      {"text": "代跑买饭订单 LUNCH-20261219-0001：请收单校验并开放抢单"}
    ],
    "metadata": {"targetRole": "fulfiller", "payloadRef": "data.order/LUNCH-20261219-0001"}
  },
  "configuration": {
    "blocking": false,
    "acceptedOutputModes": ["application/json", "text/plain"],
    "historyLength": 20,
    "callback": {"channelId": "mailbox"}
  }
}
```

- `blocking:false`：立即返回 Task（`submitted`），结果靠 `task.status` 事件或 `task.get` 轮询；`blocking:true` 为 P2 预留。
- `callback.channelId`：状态回发通道，P1 固定 `mailbox`。
- 同一 `messageId` 重发 → 返回原 Task（幂等），不新建。

### 3.4 续接消息 / task 相关 params

| 方法 | params | result |
| --- | --- | --- |
| `message.send` | 见 §3.3；续接时带 `message.taskId` 与信封 `taskId` | `{"task": Task}` 或 `{"message": Message}` |
| `task.get` | `{"id": "tsk_...", "historyLength": 20}` | `{"task": Task}` |
| `task.list` | `{"contextId"?, "state"?, "pageSize"?, "pageToken"?}` | `{"tasks": [Task], "nextPageToken": string\|null}` |
| `task.cancel` | `{"id": "tsk_..."}` | `{"task": Task}`（`state:"canceled"`，非终态才改） |

## 4. MetadataResource（通用元数据）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `collection` | string | `profile` / `config` / `index` / `channel` / `data.<domain>` |
| `key` | string | 集合内唯一；带 `/` 的版本化键（如 `order.lunch/v1`）允许 |
| `value` | any（通常 object） | 资源内容；`patch` 仅对 object 有效（浅合并） |
| `version` | integer | 从 1 开始，每次 update +1 |
| `etag` | string | 弱校验器 `W/"<16hex>"` |
| `createdAt` / `updatedAt` | string | UTC |
| `updatedBy` | string | 最后写入者 agentId |

方法 params / result：

| 方法 | params | result | 说明 |
| --- | --- | --- | --- |
| `metadata.get` | `{"collection","key"}` | `{"resource": MetadataResource}` | 不存在 → `not_found` |
| `metadata.list` | `{"collection", "prefix"?, "limit"?=50, "cursor"?}` | `{"items":[MetadataResource], "nextCursor": string\|null}` | `limit` 1–200；`cursor` 为偏移串 |
| `metadata.create` | `{"collection","key","value"}` | `{"resource"}` | 键已存在 → `conflict` |
| `metadata.update` | `{"collection","key","ifMatch","patch"}` 或 `{"...","value"}` | `{"resource"}` | **必须带 `ifMatch`**；缺 → `bad_request`（带 `currentEtag`）；不符 → `etag_mismatch`（带 `currentEtag`/`currentVersion`） |
| `metadata.delete` | `{"collection","key","ifMatch"}` | `{"deleted":true,"collection","key"}` | 同上必须 `ifMatch` |

> 本地 CLI（`md ...`，不带 `--agent`）访问自己的库，不要求 `ifMatch`；带 `--agent <对端>` 才走协议远程，受 ACL 与 `ifMatch` 约束。

### 4.1 `metadata.update` 请求（B 对 A 的订单带 etag 写回 accepted）

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SGH4YH30JGR1JXAKGMYWW",
  "kind": "request",
  "method": "metadata.update",
  "from": "elis-timus-expert",
  "to": "frand-timus-expert",
  "sentAt": "2026-12-18T14:39:47Z",
  "meta": {
    "traceId": "trace_01MA4SGH4YVJAMBZYKFRGE436C",
    "idempotencyKey": "msg_01MA4SGH4YH30JGR1JXAKGMYWW",
    "attempt": 1,
    "ttlSec": 86400
  },
  "params": {
    "collection": "data.order",
    "key": "LUNCH-20261219-0001",
    "ifMatch": "W/\"2503423d6b17a202\"",
    "patch": {
      "status": "accepted",
      "pickupCode": "PICK-018",
      "acceptedBy": "elis-timus-expert",
      "check": {"budget": "ok", "deadline": "ok"}
    }
  }
}
```

### 4.2 `metadata.update` 成功响应

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SGH8Q1YF24BZ3JXFQ9ESG",
  "kind": "response",
  "replyTo": "msg_01MA4SGH4YH30JGR1JXAKGMYWW",
  "from": "frand-timus-expert",
  "to": "elis-timus-expert",
  "sentAt": "2026-12-18T14:39:47Z",
  "meta": {"idempotencyKey": "msg_01MA4SGH8Q1YF24BZ3JXFQ9ESG",
           "traceId": "trace_01MA4SGH4YVJAMBZYKFRGE436C", "attempt": 1},
  "result": {
    "resource": {
      "collection": "data.order",
      "key": "LUNCH-20261219-0001",
      "value": {
        "acceptedBy": "elis-timus-expert",
        "budget": 28,
        "canteen": "一食堂",
        "check": {"budget": "ok", "deadline": "ok"},
        "customer": "张三",
        "deadline": "12:20",
        "menu": [{"name": "香辣鸡腿饭", "qty": 1}, {"name": "冰豆浆", "qty": 1}],
        "orderId": "LUNCH-20261219-0001",
        "pickupCode": "PICK-018",
        "status": "accepted"
      },
      "version": 2,
      "etag": "W/\"a9e32430861d3beb\"",
      "createdAt": "2026-12-18T14:39:16Z",
      "updatedAt": "2026-12-18T14:39:47Z",
      "updatedBy": "elis-timus-expert"
    }
  }
}
```

### 4.3 `metadata.update` 请求（C 抢单：带 etag 把 B 的 `data.grab` 置 claimed）

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SH2YR6Z6FS3ZER7F8Y965",
  "kind": "request",
  "method": "metadata.update",
  "from": "grace-timus-expert",
  "to": "elis-timus-expert",
  "sentAt": "2026-12-18T14:40:05Z",
  "meta": {"traceId": "trace_01MA4SH2YR8TAKV41MMDCS2WWR",
           "idempotencyKey": "msg_01MA4SH2YR6Z6FS3ZER7F8Y965", "attempt": 1, "ttlSec": 86400},
  "params": {
    "collection": "data.grab",
    "key": "GRAB-20261219-0001",
    "ifMatch": "W/\"c3a1f0b7e94d2a55\"",
    "patch": {"state": "claimed", "claimedBy": "grace-timus-expert", "claimSeq": 1}
  }
}
```

## 5. Task / TaskStatus / Artifact

### 5.1 Task

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | `tsk_<ULID>` |
| `contextId` | string | 继承自 Message |
| `status` | TaskStatus | 见 §5.2 |
| `artifacts` | array | 见 §5.3，可为空 |
| `history` | array | Message 数组（含首条入站消息与后续状态消息） |
| `metadata` | object | 实现附加：`{"peer":"<对端 agentId>", "role":"client"\|"server", "sourceMessageId":"msg_..."}` |

### 5.2 TaskStatus

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `state` | string | `submitted` / `working` / `input-required` / `auth-required` / `completed` / `failed` / `canceled` / `rejected` |
| `timestamp` | string | UTC |
| `message` | Message | 可选；状态说明（`role:"agent"`，`parts:[{text}]`，`metadata.language`） |

终态集合：`completed`、`failed`、`canceled`、`rejected`（事件 `final:true`）。

### 5.3 Artifact

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `artifactId` | string | `art_<ULID>` |
| `name` | string | 制品名，如 `proof`（骑手履约）/ `delivery`（收单台中继） |
| `description` | string | 可选 |
| `parts` | array | Part 数组（通常 `[{"data":{...},"mediaType":"application/json"}]`） |
| `extensions` | array | 可选；如 `["urn:timus:a2a:order:v1"]` |

终态事件示例（`task.status`，`final:true`，带制品）：

```json
{
  "a2a": "1.0",
  "id": "msg_01MA4SHCH8JYDTBJDQCP3ZFXX8",
  "kind": "event",
  "method": "task.status",
  "from": "elis-timus-expert",
  "to": "frand-timus-expert",
  "sentAt": "2026-12-18T14:40:15Z",
  "contextId": "ctx_LUNCH-20261219-0001",
  "taskId": "tsk_01MA4SFKM4NW8GMQ3KFA16VXRP",
  "meta": {"traceId": "trace_01MA4SHCH4D28RBQ50NWX8P2XD"},
  "params": {
    "taskId": "tsk_01MA4SFKM4NW8GMQ3KFA16VXRP",
    "state": "completed",
    "final": true,
    "status": {
      "state": "completed",
      "timestamp": "2026-12-18T14:40:15Z",
      "message": {
        "messageId": "msg_01MA4SHCH92K3Y7G0D1JZQ2V5R",
        "role": "agent",
        "parts": [{"text": "骑手 grace 已送达并上传凭证：小票 RC-20261219-018 金额 22 元，12:08:40 送达"}],
        "metadata": {"language": "zh-CN"}
      }
    },
    "artifacts": [
      {
        "artifactId": "art_01MA4SHCH7GPJPCYEVPF3SAPNY",
        "name": "delivery",
        "parts": [
          {"data": {"orderId": "LUNCH-20261219-0001", "runner": "grace-timus-expert",
                    "receiptNo": "RC-20261219-018", "amount": 22.0,
                    "deliveredAt": "2026-12-19 12:08:40", "deliveryFee": 5.0},
           "mediaType": "application/json"}
        ]
      }
    ]
  }
}
```

## 6. 业务数据约定（`urn:timus:a2a:order:v1`）

| 资源 | key 约定 | value 关键字段 | 写者 |
| --- | --- | --- | --- |
| `index` | `order.lunch/v1` | `targets:[{agent, role, purpose}]`、`payloadRef:"data.order"` | A |
| `data.order` | `LUNCH-<yyyyMMdd>-<seq>` | `orderId`, `customer`, `canteen`, `menu`, `budget`, `deadline`, `status`(created/accepted/claimed/delivered/completed/cancelled)；B 可补 `acceptedBy`, `pickupCode`, `check`；A 可补 `proof` | A 建；B、C 带 etag 更新（C 仅限改单/撤单被授权字段） |
| `data.grab` | `GRAB-<yyyyMMdd>-<seq>` | `grabId`, `orderId`, `state`(open/claimed/completed/cancelled), `claimDeadline`, `deliveryFee`, `pickupCode`, `claimedBy`, `claimSeq`, `replacement` | B 建；C 带 etag 抢占/回写 |
| `data.fulfillment` | `RUN-<yyyyMMdd>-<seq>` | `fulfillmentId`, `orderId`, `runner`, `state`(claimed/picked_up/delivering/delivered/sold_out/canceled), `pickupCode`, `receipt`, `eta`, `deliveredAt`, `proof` | C |

没有 `data.order_note`，也没有 `data.registration`：代跑买饭链路只有 `data.order` → `data.grab` → `data.fulfillment` 三个业务集合。

`config` 初始化 schema：A `order.lunch.schema/v1` + `index.schema.v1`；B `grab.schema/v1`；C `run.schema/v1`（均随 `agent.handshake` 的 `result.config` 返回）。

## 7. 方法 params / result 速查

| 方法 | params | result |
| --- | --- | --- |
| `agent.card` | `{}` | `{"card": AgentCard}` |
| `agent.handshake` | `{"want":["card","config","channel","permissions"]}` | `{"card", "config":[MetadataResource], "channel", "permissions":{"collections":{...}}}` |
| `metadata.get` | `{"collection","key"}` | `{"resource"}` |
| `metadata.list` | `{"collection","prefix"?,"limit"?,"cursor"?}` | `{"items":[...], "nextCursor"}` |
| `metadata.create` | `{"collection","key","value"}` | `{"resource"}` |
| `metadata.update` | `{"collection","key","ifMatch","patch"\|"value"}` | `{"resource"}` |
| `metadata.delete` | `{"collection","key","ifMatch"}` | `{"deleted":true,"collection","key"}` |
| `message.send` | `{"message": Message, "configuration": {...}}` | `{"task": Task}`（`blocking:false`） |
| `task.get` | `{"id", "historyLength"?}` | `{"task": Task}` |
| `task.list` | `{"contextId"?,"state"?,"pageSize"?,"pageToken"?}` | `{"tasks":[...], "nextPageToken"}` |
| `task.cancel` | `{"id"}` | `{"task": Task}` |
| `task.status`（event） | `{"taskId","state","final","status":TaskStatus,"artifacts":[...]}` | 无（event） |

`agent.list` 不是线上方法，是本机 CLI（`a2a.py list`）读 `registry/agents.json` 的发现入口；`agent.card` 也是本地 `card [--agent]` 读取。

## 8. Error 对象与错误码

```json
{"code": "forbidden", "message": "elis-timus-expert 无权 create data.order",
 "retryable": false, "details": {"collection": "data.order", "op": "create"},
 "traceId": "trace_01MA4SH2K823Q0J2S6C1GE091V"}
```

| code | 含义 | retryable | 常见 details |
| --- | --- | --- | --- |
| `bad_request` | 入参非法（缺字段、patch/value 同时给、缺 ifMatch） | false | `currentEtag`（缺 ifMatch 时） |
| `unsupported_version` | `a2a` 版本不是 `1.0` | false | — |
| `method_not_found` | 未知 `method` | false | — |
| `unauthenticated` | P2 未带有效令牌 | false | — |
| `forbidden` | ACL 拒绝（`x-timus.access` 未授权该 collection 的 op） | false | `collection`, `op` |
| `not_found` | 资源 / 任务 / Agent 不存在 | false | — |
| `conflict` | create 时键已存在 | false | — |
| `etag_mismatch` | `ifMatch` 与当前 etag 不符 | false | `currentEtag`, `currentVersion` |
| `rate_limited` | 限流 | **true** | `retryAfterSec`? |
| `timeout` | 处理超时 | **true** | — |
| `internal` | 内部错误 | **true** | — |

## 9. 与开放 A2A 的映射

| 本协议 | 开放 A2A |
| --- | --- |
| `AgentCard` / `x-timus` | `AgentCard` + 扩展 |
| `GetAgentCard`（HTTP `GET /.well-known/agent-card.json`） | `agent.card`（及 `agent.list` 本机目录） |
| `SendMessage` | `message.send` |
| `GetTask` / `ListTasks` / `CancelTask` | `task.get` / `task.list` / `task.cancel` |
| `SendStreamingMessage` / `pushNotificationConfig` | `task.status` 事件（mailbox 异步推送）/ `configuration.callback` |
| `Message` / `Part` / `Task` / `TaskStatus` / `Artifact` | 同名同义 |
| 标准绑定（JSONRPC / HTTP+JSON / gRPC） | 扩展 `TIMUS_MAILBOX`（P1）/ `JSONRPC`（P2） |
| 扩展 URI | `urn:timus:a2a:metadata:v1`、`urn:timus:a2a:order:v1` |

## 10. 校验规则（实现与 schema 一致）

1. 顶层必须有 `a2a == "1.0"`、`id`、`kind`、`from`、`to`、`sentAt`、`meta`。
2. `kind=="request"` 必须有 `method` 与 `params`（对象）；`kind=="response"` 必须有 `replyTo` 且 `result`/`error` 恰有一个；`kind=="event"` 必须有 `method` 与 `params`。
3. `from != to`；接收时 `to` 必须等于自己的 agentId，否则进 `deadletter`（`recipient_mismatch`）。
4. `message.send`：`params.message.parts` 非空，每个 part 有 `text`/`data`/`url`/`raw` 之一。
5. `metadata.update`：`patch` 与 `value` 恰有一个；远程必须带 `ifMatch`。
6. `task.status`：`state` ∈ 8 个状态；`final == (state ∈ 终态集合)`。
7. `etag` 格式 `W/"<16 hex>"`；`version` 为正整数。
8. 未知字段忽略；未知 `kind` → `deadletter`；未知 `method` → `method_not_found` 错误响应。

JSON Schema 见 `docs/a2a-message.schema.json`（`$defs` 含 envelope 三分支、AgentCard、Message、Part、Task、TaskStatus、Artifact、MetadataResource、Error）。
