# 报名登记页（HTML）+ 本地提交服务

目标：报名者打开网页**先看到活动海报页**，点「立即报名」进入**报名登记页**填写「姓名 / 联系方式」，点击提交后**经 timus-runtime 连接器直接写入云端「活动报名」表**，页面显示云端返回的记录 ID。适用于用户要「能直接填、能收集的报名页」的场景，而不是只在对话里收名单。

页面是**单文件双视图**（`#viewPoster` 海报页 / `#viewRegister` 报名页），用 hash 路由切换，不重载页面，不丢表单与回执状态。

```
浏览器 http://127.0.0.1:8787/
   │  默认显示海报页 #viewPoster（主视觉 + 标题/Slogan + 时间地点规模 +「立即报名」）
   │  点「立即报名」→ #/register，切到报名页 #viewRegister
   │  点「返回海报」→ #/，切回海报页
   │  报名页 POST /api/register  {name, contact}   (application/json, 同源)
   ▼
server/server.js  (127.0.0.1:8787，零依赖 Node ≥ 18)
   │  服务端校验 → spawn 本机连接器 server.js --local-env (stdio MCP)
   ▼
timus-runtime 连接器 → apaas_add_record → 云端表「活动报名」(app=DEV)
   │  返回 {"data":"<recordId>","traceId":"-"}
   ▼
报名页显示「云端记录 ID：<recordId>」，并存一条本机脱敏回执
```

## 1. 文件约定

| 文件 | 来源 | 说明 |
|---|---|---|
| `output/报名表-<活动名>.html` | 复制 `assets/registration-page/报名表模板.html`，全文替换活动名 / Slogan / 亮点标签 / `ACTIVITY` / `STORAGE_KEY` | 单文件、无外部 CDN/字体/图片、纯内联 SVG + CSS，手机端优先；必须保留全部 id 与路由 |
| `server/server.js` | 复制 `assets/registration-server/server.js` | 零依赖后端，托管页面 + `/api/register` |
| `output/策划案-<活动名>.md` §报名表 | 在报名章节补「报名登记页 + 提交服务」说明 | 写清启动方式与当前是「本机可跑、未对外发布」 |

启动（在工作区根目录）：

```bash
ACTIVITY='<活动名>' node server/server.js        # 默认 http://127.0.0.1:8787/
```

可配环境变量：`PORT`（默认 8787）、`ACTIVITY`（必配为当前活动名）、`APP_NAME`（默认 `DEV`）、`TABLE_NAME`（默认 `活动报名`）、`PAGE_FILE`（默认取 `output/` 下第一个 `报名表*.html`）、`TIMUS_CONNECTOR_DIR`、`TIMEOUT_MS`（默认 45000）。

- 页面必须以 `http://127.0.0.1:<PORT>/` 访问；用 `file://` 直接打开时页面顶部显示 `#fileWarn` 提示无法连接服务，提交会失败并保留输入。
- 活动名由**服务端**固定写入 `S.活动`，请求体中的 `activity` 一律忽略，防前端篡改。

## 2. 页面契约（必须保持的 id 与行为）

| 元素 / 行为 | 要求 |
|---|---|
| `#regForm` | 表单，`novalidate`，监听 `submit` 调 `preventDefault()` |
| `#nameInput` / `#contactInput` | 必填文本输入，`maxlength` 32 / 64；活动 `#activityInput` 只读固定为当前活动名 |
| `#nameCount` / `#contactCount` | 实时字数计数 `n / 32`、`n / 64` |
| `#nameErr` / `#contactErr` | 字段级错误，`class="msg err"` + `.show` 显示 |
| `#contactWarn` | 非 11 位手机号且非邮箱时只给黄色提醒，**不阻断提交** |
| `#submitBtn` / `#submitLabel` | 提交中禁用并显示「提交中…」+ 旋转图标，防重复提交；成功后保持禁用直到「再填一份」 |
| `#submitError` / `#submitErrorText` | 网络或上游失败时显示可读中文提示，保留用户输入可直接重试 |
| `#result` / `#ridText` | 成功面板；`#ridText` 文案 `云端记录 ID：<record_id>`；按钮 `#copyOneBtn`（复制回执）、`#againBtn`（再填一份，清空输入并恢复按钮） |
| 本机回执列表 `#list` / `#countPill` / `#empty` | 存 `localStorage`（key 按活动区分，如 `ai-challenge-receipts-v1`）；只存 `record_id/name/contact/activity/ts`；联系方式**脱敏展示**（`138****0000`、`l***i@example.com`）；含「复制全部回执」「清空本机回执」（清前 `confirm`，并声明不会删除云端数据，清空后 `#result` 关闭、按钮恢复） |
| 复制回执文案 | `【活动报名回执】活动 / 姓名 / 联系方式 / 云端记录 ID / 提交时间` |
| 安全写法 | 所有用户输入只用 `textContent` 写入 DOM，禁止 `innerHTML` 拼接 |
| 隐私告知 | 表单内固定一段：联系方式仅用于本次报名登记与活动通知，不出现于海报、推文或公开名单 |
| 视觉 | 深色科技风（深蓝/紫罗兰渐变 + 网格 + 光晕卡片），主标题/副标题/信息 chips 与主海报一致；未定项写「待定」 |
| 提交请求 | `fetch('/api/register', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name, contact})})`；不发送 activity |

## 3. 服务端契约（`assets/registration-server/server.js`）

- 仅监听 `127.0.0.1`；只响应 `GET /`（及 `/index.html`、`/报名表*.html` 文件名）、`GET /api/health`、`POST /api/register`，其余 404。
- `POST /api/register` 处理顺序与状态码：

| 情况 | 状态码 | 返回 `error.code` |
|---|---|---|
| `Content-Type` 不是 `application/json`（含缺失） | 415 | `unsupported_media_type` |
| 请求体 > 16KB | 413 | `payload_too_large` |
| 非法 JSON / 非对象（数组、null） | 400 | `invalid_request` |
| 姓名为空、>32 字、含控制字符/换行 | 400 | `invalid_name` |
| 联系方式为空、>64 字、含控制字符/换行 | 400 | `invalid_contact` |
| 连接器缺失/启动失败/异常退出/超时/工具报错/协议错误 | 502 | `connector_missing` / `connector_error` / `connector_exit` / `timeout` / `upstream_error` / `rpc_error` |
| 成功 | 200 | `{ok:true, record_id, activity, warning}` |

- 校验规则与 `scripts/validate_registration.py` **逐条一致**：trim 后判空与长度；拒 `\x00-\x1F`、`\x7F`；非 `^1[3-9]\d{9}$` 且非邮箱只写 `warning` 字符串，不拦提交。
- 响应头：`Cache-Control: no-store`、`X-Content-Type-Options: nosniff`；页面另加 `Referrer-Policy: no-referrer`。`Content-Type` 强校验同时挡住跨站 `text/plain` 表单提交。
- 畸形 URL（如 `/%ZZ`）→ 400 `bad_request`，**不得**让进程崩溃；`sendJson` 在响应已结束/已销毁时直接返回；超长请求体先回 413 再 `req.resume()` 丢弃剩余数据（不要先 `req.destroy()` 否则客户端收不到响应）。

### 连接器调用（stdio MCP 客户端，逐请求拉起）

1. `spawn(process.execPath, [CONNECTOR_ENTRY, '--local-env'], {cwd: CONNECTOR_DIR, env: process.env})`；连接器目录默认 `~/.workbuddy/mcp-servers/timus-runtime-connector`，入口 `server.js`。
2. 写入（行分隔 JSON）：`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"activity-registration-backend","version":"1.0.0"}}}`，随后 notification `notifications/initialized`。
3. 收到 `id:1` 响应后发 `{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"apaas_add_record","arguments":{"app_name":APP_NAME,"table_name":TABLE_NAME,"fields":[{"name":"S.姓名","value":name},{"name":"S.联系方式","value":contact},{"name":"S.活动","value":activity}]}}}`。
4. 读到 `id:2` 响应即 `kill('SIGKILL')` 子进程。要处理：`child.on('error')`、`child.on('exit')`（未收口则按 `connector_exit` 失败）、`child.stdin.on('error')`（子进程早退的 EPIPE，不能让它变成未捕获异常）、45s 总超时。
5. `result.isError === true` 时，从 `result.content[0].text` 用 `/错误码[：:]\s*([^\s]+)/` 提取上游 `errorCode`，映射为面向用户的中文提示：
   - `timeout` / `network_error` / 连接器 `timeout` → 「报名服务连接超时，请稍后重试」
   - `unauthorized` / `forbidden` → 「报名服务鉴权失败，请联系活动负责人」
   - `kits_lowcode_error_table_config_not_found` → 「报名表配置异常，请联系活动负责人」
   - 其他 → 「报名服务暂时不可用，请稍后重试」
6. 成功：`JSON.parse(result.content[0].text)`。**实测 `apaas_add_record` 返回 `{"data":"reczz...","traceId":"-"}`，`data` 字符串本身就是新记录 ID**；`extractRecordId` 先取 `data` 字符串，再兼容 `data.id`、`data.recordId`、`data.record.id`、`data.rows[0].id`、`data.data.id`、`id` 等路径。拿不到 ID 时仍返回成功但 `record_id=""`（页面显示「已写入（未返回 ID）」）。

### 安全与隐私红线

- **令牌不进入页面、后端源码、对话或日志**：后端不读 `.env.local`、不持有令牌，只依赖连接器自身 `--local-env` 读取本机配置；`spawn` 只传 `process.env`。
- 日志只写：启动信息、`POST /api/register <状态码> <error.code>`、`record=<id>`、连接器首行脱敏日志截断 160 字。**禁止记录姓名、联系方式、请求体**。
- 优雅关闭：`SIGINT`/`SIGTERM` 关服务器后退出；端口占用给 `EADDRINUSE` 提示并退出。

## 4. 验证清单（产出后必跑，尽量不写云端）

1. `node --check server/server.js`；模块导出 `validateRegistration / extractRecordId / parseToolResult / createServer`，可直接 `require` 做断言（不要在被 require 时监听端口）。
2. 启动服务后 curl：`GET /api/health` → 200；`Content-Type: text/plain` → 415；非法 JSON → 400；>16KB → 413；`--path-as-is /%ZZ` → 400 且**进程仍存活**；空姓名 / 缺联系方式 → 400。
3. 浏览器（或无头 Chrome）打开 `http://127.0.0.1:8787/`：标题、活动只读值、`#fileWarn` 隐藏；空提交只在本地提示「请填写姓名 / 请填写联系方式」，不发请求。
4. 端到端真实提交会写入云端（**写前须确认，或用明确标注的联调测试数据**，如姓名「联调测试（请忽略）」、邮箱 `test@example.com`），验证页面 `#ridText` 显示云端返回 ID，再用 `apaas_page_records` 核对 `S.姓名 / S.联系方式 / S.活动` 三个字段值。测试记录要删除时，先复述 id 列表征得用户确认；用户选择保留就不删，在回复里明确告知哪些是测试记录。
5. 对外分发前说明限制：当前只绑 `127.0.0.1`、依赖本机连接器与凭据，适合本机/内网演示；公网发布需部署到可访问主机、配置连接器凭据，并补验证码/频控/幂等去重。每个请求会新起一次连接器进程（含上游耗时通常数秒），属预期。

## 5. 换活动时改哪里

- 页面：`<title>`、badge、`h1`、Slogan、信息 chips、只读活动输入值、JS 顶部 `ACTIVITY`、页脚文案、`localStorage` key、回执抬头。
- 后端：启动命令里的 `ACTIVITY`（或 `PAGE_FILE` 指向新页面）；表名/字段变了先同步 `skills/timus-app-data/references/timus-team.yaml` 与 `registration-schema.md`。
- 策划案 §12 的报名登记页段落同步改文件名与启动命令。
