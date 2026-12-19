# harmy-expert / Harmy 哈米

质量管理专家，用于识别并提出 BUG 问题。

- `agents/harmy-expert.md`：角色定义与边界。
- `skills/timus-app-data/`：数据层脚本与语义包 `references/timus-team.yaml`（`team_code` 即 `app_name`，`roles` 声明角色字段，`members` 是本地姓名→open_id 映射）。
- `skills/defect-management/`：缺陷看板（行 = 负责人、列 = 状态，拖拽改状态，按项目筛选，创建缺陷）。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r harmy-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*' '.in_use/*' '.pending-preview-session'`。
