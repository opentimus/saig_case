---
name: create-project-plan
description: 创建项目计划：选项目、导入计划，在 HTML 甘特图中拖动编辑起止与优先级，点「保存并写入」由页面直连网关逐条写入项目计划表。强制以 HTML 页面展现，禁止只回文字。触发词：创建项目计划、新增项目计划、导入计划、甘特图。
---

# 创建项目计划

选定项目后当轮生成并展示 HTML 甘特图。无数据时传 `rows: []`，不造示例任务。仅由用户在页面保存写入。

## 选项目
```
python3 ../timus-app-data/scripts/timus_api.py --app 03.SPMP.TIMUS --table 签约项目 --json \
  --where S.状态=进行中 --fields S.项目ID,S.项目
```
只有一个进行中项目直接采用；多个让用户选「项目名（项目ID）」；为空才停止。

## 生成并预览
1. 本地转发器 `/ping` 返回 `{"ok":true}` 时复用，否则运行 `python3 scripts/csp_relay.py`。端口冲突时设置 `CSP_RELAY_PORT` 并同步修改下方端口。
2. `python3 scripts/build_plan_html.py --input <json> --output <项目计划-项目名.html> --relay-port <端口>`
   JSON 含 `project_id`、`project_name`、`rows`，可 `--input -` 从 stdin 传。令牌写同目录 `timus-cred.js`（600），HTML 不含令牌。
3. 用内置浏览器展示，无法打开时给链接。后续更新覆盖同一路径。

页面为「表格 + 甘特」合一：行内直接编辑里程碑/任务/角色/估点/起止，拖条形或边缘改起止，拖行首改顺序，行尾删行，行间插入条可插空行；可视 10 行，超出内部滚动。

## 导入与归一化
接收 CSV / Markdown / JSON，七字段：`S.里程碑`、`S.任务`、`S.角色`、`S.估点`、`S.优先级`、`S.第几天开始`、`S.第几天结束`。
- `S.估点` 走 `python3 ../timus-app-data/scripts/point_util.py <值>`，两位小数。
- 后三项必须是整数且 `结束 >= 开始`，不满足就问用户。
- 字段名只用语义包 `platform_field`，禁猜。重新生成并展示。

**页面内导入计划**（助手不做）：弹窗按 `S.状态 = 未下发` 查特性源（默认 `DEV / 产品特性`），勾选加成甘特行：`里程碑←S.功能区块`、`任务←需求-业务领域-技术分层-结构设计-产品特性`、`角色←S.角色`、`估点←S.估点`，默认第 1–2 天。已导入的置灰。

**写入契约**（页面负责，助手勿重做）
- `POST {apiBase}/api/lowcode/normal/dify/app/table/record/add`，载荷 `{appName:"<语义包 team_code>", tableName:"项目计划", record:{payloadFieldList:[...]}}`。
- Text（`S.项目ID`/`S.里程碑`/`S.任务`/`S.角色`）用 `[{"text":"<值>","type":"text"}]`；Number（`S.估点`/`S.优先级`/`S.第几天开始`/`S.第几天结束`）传数字。
- 不写 `S.计划ID`(AutoNumber)、`S.项目`(Lookup)。**`payloadFieldList` 出现 `value:null` 会 500**，空值不传该字段。
- 特性行写入成功后，逐条 `record/edit` 把特性源 `S.状态` 改「已下发」（SingleSelect 传裸字符串）；失败行不改状态。

**边界**：令牌只在 `timus-cred.js`（600），禁分发/提交/页面明文；转发器只绑 127.0.0.1、只转发白名单域名。
