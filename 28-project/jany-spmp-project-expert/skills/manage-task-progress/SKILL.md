---
name: manage-task-progress
description: 管理任务进度：按进行中的签约项目筛选，HTML 甘特图/卡片视图展示，拖动改起止、点开改里程碑/状态/任务/估点，右上角进入项目计划页增删改并导入。强制 HTML 页面展现，页面直连网关写入。触发词：进入任务管理页、打开任务管理、任务进度、管理进度、进度甘特图、导入计划到进度。
---

# 任务进度

复用内置浏览器已有页面，保留视图和编辑状态。无可用页面或要求刷新时，在技能目录运行：

```sh
python3 -u scripts/quick_start.py --serve
```

可加 `--project TPJ-053`，默认选任务最多的进行中项目。首次等约 500ms，收到首行 JSON 的 `url` 就在可见的 iab 打开。保留进程和标签页，核对项目、任务及第二行的 `warnings`。iab 不可用时只给链接。退出码 2 表示无进行中项目，其他失败查 stderr。

仅导出时改用 `--output <进度.html>`，可加 `--relay-port 47832` 或 `--no-prefetch`。转发器自动启动，`relay=failed` 时检查 `/ping` 是否返回 `{"ok":true}`。端口冲突时换端口。

分步排障时依次运行 `scripts/prepare_progress.py --output <输入.json>`、`scripts/csp_relay.py`（已有转发器则跳过）、`scripts/build_progress_html.py --input <输入.json> --output <进度.html>`。自定义端口时保持 `CSP_RELAY_PORT` 和 `--relay-port` 一致。

## 页面操作

- 甘特图拖动改日期，点击编辑。拖行头只改显示顺序。填色表示状态，左端色条表示风险。
- 卡片拖动即更新状态和负责人。未指派或缺少用户 ID 的泳道不可拖入。
- 「导入计划」按里程碑和任务名排除已有进度。回车或失焦保存单字段，Esc 撤销，双击行改里程碑，删除须确认。
- 「新增计划」支持单条或 CSV、TSV、JSON 批量创建。预览跳过无效行，确认后逐条写入。
- 单选里程碑自动全选已保存任务，可逐条取消。切换里程碑清空原选择，折叠保留。导入日期按起始日加第 N 天减 1 计算。

**写入规则**
- **无保存按钮**，改动即写。`BASE_STATE` 存每行上次落库的字段快照，`changedFields()` 只提交差异字段；无差异不发请求。同一记录按 `rowChain` 串行。
- Text 用 `[{"text":"<值>","type":"text"}]`；Number 传数字；SingleSelect 传字符串；User 负责人传 `[{"id":"on_..."}]`。
- **DateTime 两接口格式相反**：`record/edit` 只认毫秒时间戳（传字符串 403）；`record/add` 只认 `"YYYY-MM-DD HH:mm:ss"`（传数字 500）。页面已封装 `dateVal()`/`dateFields()`。
- **`payloadFieldList` 里出现 `value:null` 会 500**（报「网络不稳定」，实为空值导致）。留空就不传该字段；编辑清空「第几天」传 `0`。
- 端点：`record/add`、`record/edit`、`record/page`、**`record/delete`**（不是 `remove`，后者 404）。
- 只读字段不写：`S.任务ID`(AutoNumber)、Lookup 类、`S.风险系数`(Formula)。
- **风险系数回查**：`S.风险系数` 是 Formula，写入后平台重算。**必须用 `page`**（`record/info` 返回选项 ID 而非文本）。按 `[0,450,900]ms` 重试直到取到非空值，失败不弹错。

**边界**：预览凭证只在内存，导出时写入 `timus-cred.js`（600），禁止分享或提交；转发器只绑 127.0.0.1、只转发白名单域名。写入失败看页面状态栏，必要时才按对话式口径补写。
