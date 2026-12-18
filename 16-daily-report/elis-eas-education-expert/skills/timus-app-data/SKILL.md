---
name: timus-app-data
description: Timus 本地数据层（EAS 教务）：语义包解析成平台参数、本地缓存查改删、payload 渲染页面、页面直连网关的本机凭证。
---

# 数据层

语义包 `references/timus-team.yaml` 定义 EAS 的班级、教师、学生、课程和选课记录。

| 要做的事 | 命令 |
| --- | --- |
| 列应用与各表记录数 | `data_tool.py list [--app EAS]` |
| 名称解析成平台参数（`app_name` / `table_name` / `platform_field`） | `data_tool.py resolve table\|field --app EAS --table course --name S.课程` |
| 查本地缓存 | `data_tool.py query --app EAS --table course [--where 字段=值] [--fields 字段]` |
| 改 / 删本地记录 | `data_tool.py set\|delete --app EAS --table course [--record ID \| --where 字段=值]` |
| 只写本地缓存（批量 / 从源表复制） | `add_data.py --app EAS --table course --row '字段=值\|字段=值'`；或 `--from 源表 --map 目标=源` |
| payload → 自包含 HTML 页面 | `build_html.py --payload data.json --output page.html` |
| 生成 `timus-cred.js` 本机凭证（600） | `build_cred.py --dir <与页面同目录>`；course-management 建页时已自动调用 |

参数见各脚本 `-h`。`team_code` 即 `app_name`（当前 `EAS`）；`platform[language]` 是平台表 / 字段标识名；顶层 `teacher_id` 仅用于课程表单默认值。

1. 平台参数只用脚本返回的 `app_name` / `table_name` / `platform_field`，不猜字段名；中英别名（`S.课程` / `course_name`）都能解析，命中多条会列候选。
2. 本地脚本永不写平台：平台读写走 `timus-runtime` 的 `apaas_*`，课程 / 成绩由用户在页面点击落库。
3. 值不能含 `#` / 引号 / 逗号 / `}`；只读字段（`*@read_only`，如 `S.课程ID` / `S.已报人数` / `S.状态`）不可写。
4. stdout 只有 JSON；非 0 按 stderr 改参数或问用户，不重试。
