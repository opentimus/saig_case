---
name: event-planning
description: 活动策划全流程：主题 → 策划案、宣传文案、海报（ImageGen）、报名登记页（HTML + 本地提交服务，提交经 timus-runtime 直接写云端活动报名表）；也支持校验对话中收到的报名名单并逐条写入云端表。
---

# 活动策划

输入一个主题，产出可执行的活动方案；活动确定后承接报名：可交付一个**点提交就经连接器写入云端表的报名登记页**，也可校验对话里收到的名单再逐条写入。

## 一、主题 → 策划案 / 文案 / 海报

1. **先澄清再动笔**：时间、地点、面向人群与规模、预算量级、品牌调性、报名截止与人数上限。已给的信息不重复问；缺的关键项标「待定」，不编造。
2. **策划案**：按 `references/plan-template.md` 输出，先结论与亮点，再细表。日期只写已确认的，未定写「待定」。
3. **宣传文案**：按 `references/copy-guide.md` 分渠道输出：主 Slogan、公众号推文、朋友圈/社群短文案、海报口号。不虚构嘉宾、奖品、名额、主办方。
4. **海报**：按 `references/poster-spec.md` 调用 ImageGen 生成，画面只放已确认信息，产出存工作区 `output/`，交用户审图，不自行发布。

## 二、报名表与报名登记页

报名表即云端表「活动报名」（`tblHQ5BwfGFhQAC8`，app `DEV`，team_code `DEV`），字段 schema 固定三项：`S.姓名`、`S.联系方式`、`S.活动`（均 Text）。字段与平台名的权威来源是同专家包 `skills/timus-app-data/references/timus-team.yaml`；表或字段改名时同步那份语义包。

字段与提交细节见 `references/registration-schema.md`；网页路径的完整契约见 `references/registration-page.md`。

### 路径 A：报名登记页（默认，网页提交直接落云端）

用户要「能直接填的报名页 / 报名链接 / 二维码落地页」时走这条：

1. **写页面** `output/报名表-<活动名>.html`：单文件、无外部依赖、手机端优先、与主 KV 同配色；字段对齐 schema（姓名 / 联系方式 / 活动只读），校验、错误提示、成功面板、本机脱敏回执等 DOM id 与行为严格按 `references/registration-page.md` §2。未定信息（时间/地点/规模）写「待定」。
2. **起服务**：把 `assets/registration-server/server.js` 复制到工作区 `server/server.js`（零依赖 Node ≥ 18），在工作区根目录运行 `ACTIVITY='<活动名>' node server/server.js`（默认 `http://127.0.0.1:8787/`；`PAGE_FILE` 默认取 `output/` 下第一个 `报名表*.html`）。
3. **提交链路**：页面 `POST /api/register`（仅 `application/json`）→ 服务端校验（规则同 `scripts/validate_registration.py`，`S.活动` 由服务端固定）→ `spawn` 本机连接器 `server.js --local-env` 走 stdio MCP 调 `apaas_add_record` → 云端表 → 返回 `record_id`（新增接口返回 `{"data":"<recordId>"}`，`data` 字符串即 ID）→ 页面显示「云端记录 ID：<id>」。
4. **写前确认**：端到端验证会真实写入云端表，先用明确标注的测试数据（如姓名「联调测试（请忽略）」、邮箱 `test@example.com`）并告知用户；测试记录要删除时，先复述记录 id 列表并征得确认，用户选择保留就保留并在回复中说明。
5. **验证**：按 `registration-page.md` §4 跑完语法检查、模块断言、HTTP 边界（415/400/413/畸形 URL 不崩）、页面空提交、一次真实提交 + `apaas_page_records` 核对字段。
6. **边界告知**：服务只绑 `127.0.0.1`、依赖本机连接器与凭据，当前是「本机/内网可跑、**未对外发布**」；要对外发链接或二维码，需部署到可访问主机并补验证码/频控/幂等去重。不要声称已上线或已生成真实二维码。

### 路径 B：对话收集名单（助手代写）

用户把姓名 + 联系方式直接发在对话里时：

1. 本地校验：`python3 scripts/validate_registration.py --activity '活动名'`（stdin 传 JSON，或 `--name/--contact` 单条）——只做本地格式校验，不联网。
2. 复述目标：`app_name=DEV`、`table_name=活动报名`、字段 `S.姓名 / S.联系方式 / S.活动` 与条数，征得确认。
3. 逐条调用 `timus-runtime` 的 `apaas_add_record`：字段名用平台名。
4. 回报：只报告平台实际返回的记录 ID（`data` 字符串）与失败条目；不重复写入同一条已成功记录；不重复写入已由路径 A 写入的记录。

## 三、提交后的通知

报名写入云端表即完成汇总。当前环境已连接连接器只有 `timus-runtime`（元数据读写，无发消息接口）与 `agent-mail`（邮件），**没有**向飞书群主动发消息的能力：不要声称已发飞书消息。用户需要主动飞书推送时，说明需先接入飞书消息类连接器，接入后按其工具说明发送。

## 隐私与边界

- 联系方式只用于本次报名登记，不写进日志、海报、公开文案、页面源码或对话摘要；服务端日志只记状态码、错误码与记录 ID；本机回执脱敏显示；输出报名汇总时对联系方式可脱敏。
- 不编造活动事实；不擅自对外发布页面、文案或海报；不代用户做报名决定。
- 令牌由连接设置注入，不进入技能包、页面正文、后端源码、对话或日志；后端只依赖连接器 `--local-env` 读取本机凭据，不得自行读取或转发 `.env.local`。

## 技能包文件

| 路径 | 用途 |
|---|---|
| `references/plan-template.md` | 策划案模板（含预算、倒排期、风险、KPI） |
| `references/copy-guide.md` | 分渠道宣传文案规范 |
| `references/poster-spec.md` | 海报尺寸、画面文案层级与 ImageGen 提示词模板 |
| `references/registration-schema.md` | 报名表字段 schema、两条报名路径、校验与提交 |
| `references/registration-page.md` | 报名登记页 DOM/交互契约、后端 API 契约、连接器调用与验证清单 |
| `assets/registration-server/server.js` | 零依赖报名后端模板（复制到工作区 `server/server.js` 使用） |
| `scripts/validate_registration.py` | 报名名单本地校验脚本（标准库） |
