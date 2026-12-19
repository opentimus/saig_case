---
name: timus-app-data
description: Timus 本地数据层：语义包解析成平台参数、本地缓存查改删、点数与「第 N 天」换算。
---

# 数据层

| 要做的事 | 命令 |
| --- | --- |
| 解析平台字段 | `data_tool.py resolve field --app A --table T --name F` |
| 查 / 改 / 删本地缓存 | `data_tool.py query\|set\|delete` |
| 只写本地缓存 | `add_data.py --app A --table T --row '字段=值\|字段=值'` |
| 估点归一两位小数 | `point_util.py <值>` |
| 「第 N 天」换真实日期（第 1 天 = `--start-date`） | `date_util.py batch --start-date <日期> --task '任务名\|开始天\|结束天'` |

参数见各脚本 `-h`；`references/timus-team.yaml` 的 `team_code` 即 `app_name`，`platform[language]` 是平台表 / 字段标识名。

1. 平台参数只用脚本返回的 `app_name` / `table_name` / `platform_field`，不猜字段名。
2. 本地脚本永不写平台；写入只走连接器 MCP。
3. 值不能含 `#` / 引号 / 逗号 / `}`；只读字段（`*@read_only`）不可写。
4. stdout 只有 JSON；非 0 按 stderr 改参数或问用户，不重试。
