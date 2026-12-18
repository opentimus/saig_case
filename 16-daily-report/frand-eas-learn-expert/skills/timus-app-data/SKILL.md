---
name: timus-app-data
description: Timus 语义包本地数据层：把语义包解析成平台参数、本地缓存查改删、生成页面凭证。不写平台。
---
# 数据层

| 要做的事 | 命令 |
| --- | --- |
| 解析应用和表为平台标识 | `data_tool.py resolve table --app A --name T` |
| 解析字段 | `data_tool.py resolve field --app A --table T --name X` |
| 列出应用与各表记录数 | `data_tool.py list` |
| 生成页面凭证 `timus-cred.js`（600） | `build_cred.py --dir <页面目录>` |

`references/timus-team.yaml` 的 `team_code` 即 `app_name`，`platform[language]` 是平台表 / 字段标识名；其余参数见各脚本 `-h`。

1. 平台参数只用脚本返回的 `app_name` / `table_name` / `platform_field`，禁猜字段名。
2. `data_tool.py query|set|delete`、`add_data.py` 只动本地 `records` 缓存，供脚本自用 / 排查，不代表平台状态。
3. 值不能含 `#` / 引号 / 逗号 / `}`；只读字段（`*@read_only`）不可写。
4. stdout 只有 JSON；非 0 按 stderr 改参数或问用户，不重试。
