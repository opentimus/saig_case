---
name: timus-app-data
description: Timus 本地数据层：语义包解析成平台参数、出页面、预览转发。
---

# 数据层

| 要做的事 | 命令 |
| --- | --- |
| 出页面（唯一入口） | `open_page.py customer --serve`，返回可直接打开的 url，省略 --serve 则只返回本地文件信息 |
| 查全表字段映射 | `data_tool.py resolve table --app A --table T` → `fields{字段: 平台字段}` |
| 查单字段 | `data_tool.py resolve field --app A --table T --name 字段` |
| 列应用与记录数 | `data_tool.py list [--app A]` |
| 预览转发 | `csp_relay.py`（由 open_page 自动拉起）；自检 `GET 127.0.0.1:47831/health` |

`references/timus-team.yaml`：`team_code` 即 `app_name`；`tables` 一行一表（`表名: 表 id`）；`fields` 一行一字段（`字段名: 类型[@read_only]`，SingleSelect 写作 `SingleSelect(选项1|选项2)`）；`roles` 一行一角色（`角色: 字段名`）。

1. 平台参数只用脚本返回的 `app_name` / `table_name` / `fields`，不猜。
2. 本地脚本永不写平台；写入只走 `timus-runtime` 的 `apaas_*`。
3. 值格式：Text 传 `[{"text":"<值>","type":"text"}]`，SingleSelect 传字符串，Number 传数字；`@read_only`（AutoNumber / Lookup / User / Formula / CreatedTime）不可写；值不含 `#` / 引号 / 逗号 / `}`。
4. stdout 只有 JSON；非 0 按 stderr 改参数或问用户，不重试。
