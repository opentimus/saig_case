---
name: timus-app-data
description: 维护活动报名的本地语义包与缓存：解析字段平台名、校验报名值、计算日期。
---

在本技能目录执行。脚本只操作本地数据，成功输出 JSON，失败看 stderr。

- 语义包 `references/timus-team.yaml`：应用 `DEV`（team_code `DEV`），表 `活动报名`（`tblHQ5BwfGFhQAC8`），字段 `S.姓名`、`S.联系方式`、`S.活动`（均 Text）。表或字段改名时同步这份语义包。
- 查改删缓存 `python3 scripts/data_tool.py query|set|delete --app DEV --table 活动报名`（子命令三选一，参数见各自 `-h`）
- 添加缓存 `python3 scripts/add_data.py --app DEV --table 活动报名 --row '字段=值|字段=值'`
- 日期换算 `python3 scripts/date_util.py --help`；估点取整 `python3 scripts/point_util.py 6.567`

缓存值禁用 `#`、引号、逗号和 `}`，禁止写入 `@read_only` 字段。

## 报名登记

报名表 schema、校验与提交步骤见同专家包 `event-planning` 的 `references/registration-schema.md`。云端写入用 `timus-runtime` 的 `apaas_*`（`app_name=DEV`、`table_name=活动报名`），不写本地缓存代替云端记录。
