# frand-timus-expert / Frand 弗兰德

弗兰德 Agent：选修选课 + Timus 数据维护。平台读写走连接器 `timus-runtime` 的 `apaas_*`；选修页由页面带本机凭证经 relay 写入；本地脚本只解析 / 校验 / 缓存。

- `agents/frand-timus-expert.md`：铁律与路由。
- `skills/elective-management/`：选修页，`scripts/open_elective.py` 一条命令出页面 + 凭证 + relay。
- `skills/timus-app-data/`：数据层命令与语义包 `references/timus-team.yaml`（`team_code` 即 `app_name`）。

Python ≥ 3.9，纯标准库。测试 `python3 -m unittest discover -s tests -v`；打包 `zip -r frand-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。

## 快速启动

在项目根目录运行 `python3 skills/elective-management/scripts/open_elective.py`。默认在当前用户私有临时目录中复用页面和本机转发器，返回的 `page` 是页面路径。`relay` 仅用于接口请求。已打开页面可直接刷新浏览器页面重新查询。指定不同学号或配置时用独立的 `--out` 目录避免覆盖。

页面并行加载学生、已选、全校课程，再按学生班级补查本班课程。用 `node tests/elective_loading.js` 离线验证查询顺序和刷新冲突。

## 任务记录

独立数据库 `~/.timus/frand-timus-expert/tasks.db` 首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。
智能体按指令在任务结束时写入摘要和状态。页面启动脚本与 data_tool 在参数解析后自动记录步骤，不记录页面后续点击。直接运行脚本只产生步骤。中断或未执行记账指令时可能缺失记录。

```sh
python3 skills/timus-app-data/scripts/task_log.py list
python3 skills/timus-app-data/scripts/task_log.py list --steps
```
