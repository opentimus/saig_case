---
name: task-log
description: 本 Agent 自己的本地任务历史（SQLite）：记录每项任务的摘要与状态、查询历史与脚本步骤。数据存本机 ~/.timus/frand-timus-expert/tasks.db，按 Agent 隔离，不上传。
---

# 本地任务记录

本 Agent 独占一个 SQLite 数据库 `~/.timus/frand-timus-expert/tasks.db`：目录 700、文件 600，首次运行自动创建，按本机用户保存，不随插件打包。记录时间为 UTC。

| 要做的事 | 命令（插件根目录） |
| --- | --- |
| 记录任务结果 | `python3 skills/task-log/scripts/task_log.py add success '创建午餐订单并推送给食堂收单台，等待接单'` |
| 查最近任务 | `python3 skills/task-log/scripts/task_log.py list --limit 20` |
| 查脚本步骤 | `python3 skills/task-log/scripts/task_log.py list --steps` |

## 规则

1. `status` 只能是 `success`（成功）、`partial`（部分完成）、`failed`（失败）、`cancelled`（取消）；摘要限 200 字。
2. 每项用户任务结束、最终回复前记录一次；包括问答和连接器操作，等待确认时暂不结案，只记录自己完成的动作。
3. 摘要只写操作、对象类别和结果，禁止原始输入、个人信息、成绩明细、凭证和原始报错。
4. 写日志失败时告知用户，不重做业务。
5. 日志操作本身不递归记账；脚本自动记录的 `step` 用 `--steps` 单独查看。
6. 只读写本 Agent 自己的库，不改动其他 Agent 的数据库。
