# jany-timus-expert / Jany 简尼

对话操作使用 `timus-runtime` 的 `apaas_*`。项目计划与任务进度由用户在页面操作，页面直接写入网关。

- `agents/jany-timus-expert.md`：铁律与路由。
- `skills/timus-app-data/`：数据层命令与语义包 `references/timus-team.yaml`（`team_code` 即 `app_name`）。
- `skills/create-project-plan/`：HTML 甘特图导入与拖动编辑，保存后批量写入项目计划。
- `skills/manage-task-progress/`：按进行中项目筛选任务进度，HTML 甘特图拖动改起止、导入计划，页面直连更新。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r jany-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。
