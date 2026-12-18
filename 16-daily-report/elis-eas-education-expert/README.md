# elis-timus-expert / Elis 爱丽丝

爱丽丝 Agent：查改删、课程管理（含成绩导入）。平台读写走连接器 `timus-runtime` 的 `apaas_*`；教务页面经本机网关访问平台，由用户确认写入；本地脚本只解析 / 校验 / 缓存。

- `agents/elis-timus-expert.md`：任务分流与操作规则。
- `skills/timus-app-data/`：数据层命令与语义包 `references/timus-team.yaml`（`team_code` 即 `app_name`）。
- `skills/course-management/`：课程管理卡片页（查询 / 创建 / 编辑 / 删除），展示全部课程，`teacher_id` 仅作默认教师。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`（安装 Node.js 时同时验证页面脚本）；打包 `zip -r elis-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。

## 快速打开教务页面

macOS / Linux 上运行 `python3 skills/course-management/scripts/launch.py`，用内置浏览器打开返回的 url。可选 `--page course|class|teacher|student|grade-import|grade-report`。网关仅监听本机，默认从 8801 开始选择空闲端口。工作区和连接器配置相同的请求复用服务，页面和凭证保存在用户私有临时目录。缓存不包含业务查询结果。

## 任务记录

独立数据库 `~/.timus/elis-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。页面启动脚本与 data_tool 在参数解析后自动记录步骤，不记录页面后续点击。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/timus-app-data/scripts/task_log.py list
python3 skills/timus-app-data/scripts/task_log.py list --steps
```
