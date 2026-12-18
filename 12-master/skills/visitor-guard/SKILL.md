---
name: visitor-guard
description: 由 history.py 基于同一一对一会话的 SQLite 访客消息检查安全事件、刷屏和轮次。
---

风险消息优先通知，即使已限流。其余按 config/safety-policy.yaml 检查。连续两次相同短数字或无意义字符、连续三次高度相似消息、10 秒内五条均限制本会话。每条独立访客消息计一轮，第 11 条起不再提供业务回答。重复 ID 不重复计数。敏感邀约单独拦截。只接受宿主确认的新会话。check.py 单独运行仅检查文本，不能代替 history.py。
