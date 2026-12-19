# 任务管理快捷入口

“进入任务管理页”“打开任务管理”“查看任务进度”等直接匹配 `skills/manage-task-progress/SKILL.md`。无需先搜索仓库或枚举桌面应用。

- 当前内置浏览器已有可用的任务进度页且未要求更新数据时，直接复用，保留当前视图和编辑状态。
- 否则从本目录运行 `python3 -u skills/manage-task-progress/scripts/quick_start.py --serve`，可追加 `--project TPJ-053` 指定项目。启动时可同时检查 iab 标签页。首次等待约 500ms，收到首行 JSON 的 url 就立即在可见的 iab 打开并保留标签页。进程持续运行，不等待退出。
- 仅使用 Codex 内置浏览器，优先复用标签页，无法使用时提供链接。不要自动打开外部浏览器。
