---
name: defect-management
description: 打开质量管理页，按项目查看、创建缺陷或拖拽改状态。
---

## 打开看板

1. 仅查内置浏览器 iab。显示已有本机「缺陷管理看板」或「缺陷管理.html」，保留筛选和编辑。已连接即结束。
2. 无可用页面时，在项目根目录执行 `python3 -u skills/defect-management/scripts/quick_start.py --serve`（yield_time_ms=500）。读取首行 JSON 的 url，未输出就继续读取同一进程，保持服务运行。
3. 在 iab 可见打开该 URL，优先复用失效标签。确认看板出现，调用 markDeliverable，简短回复。iab 不可用时只给链接。

## 操作

- 按负责人分行、状态分列。拖动只改状态，失败回滚。未识别状态可拖入正常列。
- 创建时按项目筛选任务，只写任务ID、问题级别、缺陷和描述。负责人由系统关联。
- 缺少 timus-cred.js 时只读。请求被拦截时运行 `python3 skills/defect-management/scripts/csp_relay.py` 后刷新。字段报错时核对页面 fields 与语义包的平台字段名。
