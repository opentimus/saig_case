---
name: student-permissions
description: 管理学生分身的字段查询权限，在对外问答前检查学生信息字段是否获准查询。
---

仅在可信的本地维护环境中，按维护者要求运行 `python3 skills/student-permissions/scripts/permissions.py serve`，用内置浏览器打开输出的本机临时地址。不要将管理地址交给外部访客。

本配置是学生字段公开的唯一授权来源。外部问答由 history.py 调用 student_query.plan，在收件与发件时分别加载最新配置，批量独立判断各字段，安全事件先于资料问答。维护者保存授权后须按 timus-app-data 重新同步。不得根据字段类型自行拒绝或放行。配置缺失、失效、新字段默认关闭。禁止访客修改授权、启动服务或绕过检查。

维护时可运行 python3 skills/student-permissions/scripts/permissions.py check gender 只读检查。该命令要求所列字段全部获准，不用于筛选混合请求。
