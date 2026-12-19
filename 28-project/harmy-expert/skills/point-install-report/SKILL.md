---
name: point-install-report
description: 点位安装报告：按任务ID上传点位图，识别安装结果并先出预览，确认后更新任务状态、记一条缺陷并反馈。
---

# 点位安装报告

触发：用户说「点位安装报告」「上传点位图」「做安装报告」或给出任务ID并要求拍照识别安装结果。

流程：**输入任务ID → 拍照上传点位图 → 识别生成预览 → 用户一次确认 → 写回状态与缺陷 → 反馈报告**。
字段与写入结构见 `references/fields.md`，判定/合并/确认规则见 `references/rules.md`。

## 0. 准备

- 平台参数一律用语义包解析，不猜字段名：`python3 skills/timus-app-data/scripts/data_tool.py resolve table --app 03.SPMP.TIMUS --table 任务进度`（app_name=`SPMP`，表 `任务进度` / `缺陷问题`）。
- 读写只走连接器 MCP（`apaas_page_records` / `apaas_get_record` / `apaas_add_record` / `apaas_edit_record`）；本地脚本只算不写。
- 中间文件放 `/tmp/point-install-report/`（先创建目录），MCP 返回原样落盘。

## 1. 输入任务ID并定位

1. 向用户要任务ID（如 `TSK-008`）。
2. `apaas_page_records`：`app_name=SPMP`、`table_name=任务进度`、`page_size=50`、`page_num=1`，`query_fields=[{"name":"S.任务ID","operator":"eq","value":"<任务ID>"}]`，`return_fields=["S.任务ID","S.任务","S.里程碑","S.项目","S.负责人","S.任务状态"]`，原始返回存 `records.json`。
3. 运行 `python3 skills/point-install-report/scripts/plan_report.py locate --records /tmp/point-install-report/records.json --task-id <任务ID>`：
   - `found`：回显任务ID、任务、里程碑、项目、负责人、当前状态，请用户确认后继续。
   - `not_found`：`available` 为空时去掉 `query_fields` 重新分页拉一次 `records.json` 再 locate；把可选任务ID列给用户重选。
   - `ambiguous`：列出候选（record_id + 项目 + 任务），让用户选定后在 `plan` 传 `--record-id`。

## 2. 拍照上传点位图

请用户拍照或上传点位图（可多张）。图片要能看清点位编号与安装状态；模糊、缺页请直接请用户重拍。

## 3. 识别并生成预览（只读）

1. 逐点识别，结果写 `/tmp/point-install-report/scan.json`（结构见 `references/rules.md`）：`point` 图上编号或位置简称，`location` 位置，`status` 取 `pass`（安装到位无异常）/ `issue`（未装或异常）/ `unknown`（看不清、被遮挡），`issue` 写异常现象，`level` 可留空由脚本推断。
2. （可选但推荐）查重复：`apaas_page_records` 表 `缺陷问题`、`query_fields=[{"name":"S.任务ID","operator":"eq","value":"<任务ID>"}]`、`return_fields=["S.缺陷ID","S.任务ID","S.缺陷","S.状态"]`，存 `defects.json`。
3. 运行：
   `python3 skills/point-install-report/scripts/plan_report.py plan --records /tmp/point-install-report/records.json --task-id <任务ID> --scan /tmp/point-install-report/scan.json [--defects /tmp/point-install-report/defects.json] [--record-id <id>]`
   输出存 `plan.json`。脚本非 0 时按其 `error` 处理：无有效点位 → 请用户重拍；其余错误先修正输入。
4. 把 `preview` 全文原样展示给用户，问是否确认写入。**展示预览前禁止调用任何写入类工具。**

## 4. 一次性确认后写回

只有用户明确确认整份预览才写入：

- 改状态（`plan.writes.status` 非 null）：`apaas_edit_record`，`app_name=SPMP`、`table_name=任务进度`、`record_id=plan.writes.status.record_id`、`fields=plan.writes.status.fields`；随后 `apaas_get_record` 回读核对 `S.任务状态`。
- 新增缺陷（`plan.writes.defect` 非 null）：`apaas_add_record`，`app_name=SPMP`、`table_name=缺陷问题`、`fields=plan.writes.defect.fields`；回读取 `S.缺陷ID` 作为 `defect_id`。
- 用户选择「只更新状态」时跳过缺陷写入；用户要求修改识别结果时改 `scan.json` 重新 `plan` 再预览，未确认不写。
- 写入结果写 `/tmp/point-install-report/result.json`：

```json
{"status_write": "ok|failed|skipped", "status_after": "已完成",
 "defect_write": "ok|failed|skipped", "defect_id": "TIS-002",
 "errors": []}
```

写入失败不盲目重试，把错误码 / traceId 记入 `errors`。

## 5. 反馈报告

`python3 skills/point-install-report/scripts/plan_report.py report --plan /tmp/point-install-report/plan.json --result /tmp/point-install-report/result.json`
把输出里的 `report` 作为回复正文（可补一句下一步建议），不额外改动报告中的数值与状态。

## 硬规则

- 只写：任务进度 `S.任务状态`；缺陷问题 `S.任务ID`、`S.问题级别`、`S.缺陷`、`S.描述`。不写，也不臆造只读字段与字段名。
- 每任务固定最多 1 条缺陷：多个异常合并进同一条的标题与描述。
- 任务状态目标仅两种：全部有效点位通过 → `已完成`；存在异常 → `进行中`。看不清的点位不改判定、只在提醒里列出。
- 预览阶段零写入；写后回读；部分失败如实报告。
