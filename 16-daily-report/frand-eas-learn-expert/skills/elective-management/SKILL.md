---
name: elective-management
description: 打开当前学生的选课管理页，由学生勾选并提交。仅查询已选课程时使用 timus-app-data。
---

1. 从项目根目录运行 `python3 skills/elective-management/scripts/open_elective.py`。沿用语义包学号和默认私有目录，自动复用本机转发器。
2. 在内置浏览器复用或打开返回的 `page`。无法预览时提供本地页面链接。不要打开 `relay` 或分享凭证文件。
3. 仅在页面加载成功后报告学号、可选和已选门数。提交结果以页面为准，快照可能延迟，禁止重试写入。
