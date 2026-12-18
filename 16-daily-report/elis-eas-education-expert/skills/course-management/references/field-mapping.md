# 教务管理字段映射

字段名 / 表名 / 下拉选项的唯一来源是 `timus-app-data/references/timus-team.yaml`（EAS app）。本文件只说明形态，不维护字段清单。

## 目标与范围

- `app_name`：`team_code` = `EAS`
- 五张表平台名：`班级信息` / `教师信息` / `学生信息` / `课程信息` / `选课记录`
- **全量访问**：四张主页面与成绩页的课程下拉均不带教师过滤；`teacher_id` 仅作为课程表单的默认教师选项，不是查询条件。
- 查询条件一律为空（`queryFieldList: []`），页面拿到全部记录后在前端统计展示。

## 可写字段（创建 / 编辑提交）

| 表 | 表单项 | 平台字段 | 类型 | 写入形态 |
| --- | --- | --- | --- | --- |
| 班级信息 | 班级名称 | `S.班级` | Text | `[{"text":"一年一班","type":"text"}]` |
| 教师信息 | 教师姓名 | `S.教师` | Text | `[{"text":"Barry","type":"text"}]` |
| 学生信息 | 学生姓名 | `S.学生` | Text | `[{"text":"艾伦","type":"text"}]` |
| 学生信息 | 班级 | `S.班级ID` | Text | `[{"text":"TBJ-002","type":"text"}]` |
| 学生信息 | 性别 | `S.性别` | SingleSelect | `"男"` / `"女"`（固定选项） |
| 课程信息 | 课程名称 | `S.课程` | Text | `[{"text":"线性代数","type":"text"}]` |
| 课程信息 | 课程简介 | `S.课程简介` | Text | `[{"text":"...","type":"text"}]` |
| 课程信息 | 班级 | `S.班级ID` | Text | `[{"text":"TBJ-001","type":"text"}]` |
| 课程信息 | 教师 | `S.教师ID` | Text | `[{"text":"TJS-011","type":"text"}]`，从教师信息表下拉选择 |
| 课程信息 | 开始时间 | `S.开始时间` | DateTime | 新增 `"2026-11-19 00:00:00"`；更新毫秒时间戳 |
| 课程信息 | 结束时间 | `S.结束时间` | DateTime | 同开始时间 |
| 课程信息 | 考核方式 | `S.考核方式` | SingleSelect | `"闭卷"`（开卷/闭卷/面试） |
| 课程信息 | 选修类型 | `S.选修类型` | SingleSelect | `"选修"`（选修/必修） |
| 课程信息 | 课时 | `S.课时` | Number | `30` |
| 课程信息 | 计划人数 | `S.计划人数` | Number | `50`；必修按班级学生数自动填充并禁填 |
| 选课记录 | 成绩 | `S.成绩` | Number | `88.5`，成绩导入页只提交变化行 |

## 只读字段

| 表 | 字段 | 类型 | 说明 |
| --- | --- | --- | --- |
| 班级信息 | `S.班级ID` | AutoNumber | 平台生成，创建后重查取 ID |
| 班级信息 | `S.创建时间` | DateTime | 展示用 |
| 教师信息 | `S.教师ID` | AutoNumber | 平台生成（当前记录形如 `TJS-011`），创建后重查取 ID |
| 教师信息 | `S.创建时间` | CreatedTime | 展示用 |
| 学生信息 | `S.学生ID` | AutoNumber | 平台生成（形如 `TXS-001`），创建后重查取 ID |
| 学生信息 | `S.班级` | Lookup | 由 `S.班级ID` 带出，只展示 |
| 课程信息 | `S.课程ID` | AutoNumber | 平台生成，创建后重查取 ID |
| 课程信息 | `S.教师` / `S.班级` / `S.已报人数` | Lookup | 只展示 |
| 课程信息 | `S.状态` | Formula | 平台计算，创建不写 |
| 选课记录 | `S.选课ID` / `S.创建日期` | AutoNumber / DateTime | 平台生成 |
| 选课记录 | `S.学生` / `S.班级` / `S.课程` / `S.选修类型` / `S.教师` | Lookup | 只展示 |

Lookup 回显形态为 `{type:1,value:[{text,type}]}`，页面逐层取 `text`；Text 字段回显为 `[{text,type}]`。

## 创建课程连带写选课记录

课程创建成功 → 取 `S.课程ID` → 按 `S.班级ID` 查 `学生信息` → 每个学生写一条 `选课记录`，只提交 `S.学生ID` + `S.课程ID`。并发 4，失败计数不重试；课程 ID 取不到或该班无学生时只提示。

## 删除口径

- 班级：有学生（学生信息 `S.班级ID`）或课程（课程信息 `S.班级ID`）引用时阻断删除。
- 教师：有课程（课程信息 `S.教师ID`）引用时二次确认并提示关联失效，不级联修改课程。
- 学生：允许删除，选课记录原样保留；页面提示选课记录的学生 Lookup 可能为空。
- 课程：沿用原确认流程，不级联删除选课记录。

## 下拉选项

- 班级：页面运行时查「班级信息」表，label = `S.班级`，value = `S.班级ID`。
- 教师：页面运行时查「教师信息」表，label = `S.教师`，value = `S.教师ID`。
- 性别：固定 `男 / 女`。
- 考核方式：固定 `开卷 / 闭卷 / 面试`；选修类型：固定 `选修 / 必修`。

## API 端点（浏览器直连网关）

| 操作 | 路径 | 请求体 |
| --- | --- | --- |
| 查询 | `/api/lowcode/normal/dify/app/table/record/page` | `{appName, tableName, record:{conjunction, queryFieldList, payloadFieldList}}` |
| 新增 | `/api/lowcode/normal/dify/app/table/record/add` | `{appName, tableName, record:{payloadFieldList}}` |
| 编辑 | `/api/lowcode/normal/dify/app/table/record/edit` | `{appName, tableName, record:{id, payloadFieldList}}` |
| 删除 | `/api/lowcode/normal/dify/app/table/record/delete` | `{appName, tableName, record:{id}}` |

鉴权：`Authorization: Bearer <CLIENT_TOKEN>`，由 `timus-cred.js` 提供，仅存本机、权限 600。页面经 `scripts/csp_relay.py` 打开：同源托管页面并把 `/relay/*` 转发到网关，绕开预览面板 CSP 限制。
