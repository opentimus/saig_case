# 学生个人问答分身 2.0

绑定在 `skills/timus-app-data/references/timus-team.yaml`。先在可信本机配置 student-permissions，默认不开放资料。运行 `python3 skills/student-permissions/scripts/permissions.py serve` 管理授权。授权改变后重新加载。插件入口为 .codebuddy-plugin/plugin.json，工作区入口为 AGENTS.md。

## 加载与问答

加载时按 timus-app-data 技能执行 sync-start → timus-runtime.apaas_page_records → sync-finish。仅取姓名校验及授权字段，姓名未授权不写资料缓存。每次同步先清空旧缓存，结果非唯一、绑定变化或失败时不使用旧值。保存权限会清除缓存，手工修改绑定须重新加载。普通资料问答只取本轮 plan.values，回复前复查权限。关闭授权不会删除已经产生的历史消息。

每个访客必须使用宿主生成的独立一对一 session_id，turn_id 是稳定的来信标识。同一会话串行处理。每条消息通过 skills/conversation-log/scripts/history.py 写入。详见 conversation-log 技能。安全判断优先于普通问答与拦截，语义标签和文本检测取并集。花钱、见面、透露或索要位置均生成一条包含当前会话截至触发消息的飞书通知，完成发送尝试并登记结果后只回复“我需要问问我的主任。”。明确失败重试一次，未知不自动重发。pending 需人工核对是否送达，防止重复推送。消息过长可能被连接器拒绝，请检查失败记录。

config/safety-policy.yaml 使用 JSON 兼容的 YAML。默认第11轮停止业务，连续三次近似内容、连续两次无意义短数字等或10秒内五条触发会话限制。风险事件不受轮次限制。脚本匹配不能保证识别所有隐喻，宿主还需提供可信语义标签。

## 宿主接入

当前插件用智能体调度连接器，不包含常驻后台服务。支持 Python 收发钩子的宿主可将 skills/conversation-log/scripts 加入模块路径，使用 history.connect()，启动调用 runtime.load(db, page_records)，收件和普通拟回复各调用 runtime.process(db, event, send_notification)。两个回调应将连接器结果解包为带 data 或 messageId 的字典。仅明确未送达可抛 runtime.NotDelivered。reply 非空直接输出，duplicate 停止，retry 重新拟答。不要同时使用两种调度方式。若宿主跳过入口、离线或中断，脚本不能保证自动执行或通知送达。

## 本机维护

维护者在可信工作区可问“今天有哪些安全提醒”“查看最近10条记录”“最后一次同步成功了吗”。conversation-query 仅在本地使用，未注册到访客插件。report.py 只读参数化查询，时间戳 UTC，日期过滤用本机时区。没有稳定跨会话访客 ID，按会话统计。SQLite sessions 为视图。历史消息是实际接收和拟发送的文本，不代表送达回执。

部署需由宿主隔离管理脚本、限制文件和工具访问，不能让访客获得任意命令执行能力。确认飞书绑定本人，告知访客会话留存及安全提醒用途。.private/conversations.sqlite3 明文保存授权缓存、会话及事件，默认不自动过期。通知对常见手机号及凭证模式做遮盖，仍可能含个人资料。按使用场景设置保留期限，禁止公开同步 .private、permissions.json 或凭证文件。

运行 `python3 -m unittest discover -s tests -v`。测试使用临时数据库和模拟推送。
