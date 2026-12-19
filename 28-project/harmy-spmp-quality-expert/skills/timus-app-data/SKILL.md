---
name: timus-app-data
description: Timus 本地数据层：语义包解析、看板页面生成、本地缓存查改删、点数与「第 N 天」换算。
---

# 数据层

| 要做的事 | 命令 |
| --- | --- |
| 生成看板页面（可选凭证） | `build_page.py defect --output <路径>` |
| 解析应用 / 表 / 字段到平台参数 | `data_tool.py resolve table\|field --app 03.SPMP.TIMUS` |
| 查 / 改 / 删本地缓存 | `data_tool.py query\|set\|delete` |
| 只写本地缓存 | `add_data.py --app A --table T --row '字段=值\|字段=值'` |
| 估点归一两位小数 | `point_util.py <值>` |
| 「第 N 天」换真实日期（第 1 天 = `--start-date`） | `date_util.py batch --start-date <日期> --task '任务名\|开始天\|结束天'` |

参数见各脚本 `-h`，内置应用 `03.SPMP.TIMUS` 仅含「缺陷问题」「任务进度」。`prep_task.py` 需另传含待办角色的 `--pack`。`references/timus-team.yaml` 的 `team_code` 即 `app_name`，`platform[language]` 是平台表 / 字段标识名；`roles` 声明脚本角色字段，`members` 是本地姓名→open_id 缓存。

1. 平台参数只用脚本返回的 `app_name` / `table_name` / `platform_field`，不猜字段名。
2. 本地脚本永不写平台；写入只走连接器 MCP。
3. 值不能含 `#` / 引号 / 逗号 / `}`；只读字段（`*@read_only`）不可写。
4. stdout 只有 JSON；非 0 按 stderr 改参数或问用户，不重试。
