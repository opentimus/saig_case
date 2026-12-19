# harmy-expert / Installer 安装师傅

安装师傅专家：按任务ID上交作业，上传点位图识别安装结果，更新任务状态与缺陷问题，推动任务进度。

- `agents/harmy-expert.md`：角色定义与边界。
- `skills/timus-app-data/`：数据层脚本与语义包 `references/timus-team.yaml`（`team_code` 即 `app_name`，`roles` 声明角色字段，`members` 是本地姓名→open_id 映射）。
- `skills/defect-management/`：缺陷看板（行 = 负责人、列 = 状态，拖拽改状态，按项目筛选，创建缺陷）。
- `skills/point-install-report/`：点位安装报告（输入任务ID + 上传点位图 → 识别并生成预览 → 一次确认后更新 `任务状态`、合并记 1 条缺陷 → 反馈报告；`scripts/plan_report.py` 只读本地 JSON，平台写入走连接器 MCP）。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r harmy-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*' '.in_use/*' '.pending-preview-session'`。
