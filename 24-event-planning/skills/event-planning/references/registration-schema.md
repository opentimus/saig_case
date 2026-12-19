# 报名表 schema 与提交

报名表是平台原生表单：云端表「活动报名」（表 ID `tblHQ5BwfGFhQAC8`，app `DEV`，team_code `DEV`）即表单本体，数据通过 `timus-runtime` 连接器写入云端。表与字段的权威定义在 `skills/timus-app-data/references/timus-team.yaml`，以那里为准。

## 字段（schema）

| 字段（平台名） | 简称 | 类型 | 必填 | 填写说明 |
|---|---|---|---|---|
| `S.姓名` | 姓名 | Text | 是 | 报名人姓名，≤ 32 字 |
| `S.联系方式` | 联系方式 | Text | 是 | 手机号或邮箱，≤ 64 字 |
| `S.活动` | 活动 | Text | 是 | 活动名称；未指定时用当前活动名 |

不收集其他字段；要加字段先改云端表与语义包，再改这里。忽略自定义字段，只用系统字段名。

## 两条报名路径

| 路径 | 适用 | 做法 |
|---|---|---|
| **A. 报名登记页（网页提交，直连云端）** | 用户要「能直接填、能收集」的报名页 / 二维码链接 | 按 `references/registration-page.md` 产出 `output/报名表-<活动名>.html` + 复制 `assets/registration-server/server.js` 到 `server/server.js`，启动 `ACTIVITY='<活动名>' node server/server.js`；报名者点「提交报名」→ `/api/register` → 连接器 `apaas_add_record` → 云端表，页面显示云端记录 ID。**这是默认优先路径。** |
| **B. 对话收集名单（助手代写）** | 用户直接把姓名+联系方式发在对话里 | 本地校验 → 复述目标与条数并确认 → 逐条调用 `timus-runtime` 的 `apaas_add_record` → 只回报记录 ID |

两条路径不能互相替代：A 不需要助手逐条调用工具，提交即落表，但**只监听本机 `127.0.0.1`**，未部署前不能当公网报名链接对外发；B 适用于用户已在对话里给出名单的情况。

## 校验（本地 / 服务端，规则一致）

```bash
# 批量：stdin 传 JSON 数组
python3 scripts/validate_registration.py --activity '春季分享会' <<'JSON'
[{"name": "张三", "contact": "13800000000"}]
JSON

# 单条
python3 scripts/validate_registration.py --activity '春季分享会' --name 张三 --contact 13800000000
```

- 输出 JSON：`ok`、`rows`（规范化后的记录）、`errors`、`warnings`。
- 校验项：姓名/联系方式 trim 后非空且不超长、无控制字符与换行（`\x00-\x1F`、`\x7F`）；活动名非空。联系方式既非 11 位手机号（`^1[3-9]\d{9}$`）也非邮箱时只给 warning，不阻断（座机、`\tx` 等也可用）。
- 退出码 0 表示全部通过，2 表示有错误；有错的条目不提交。
- 网页路径的服务端用同一套规则（见 `registration-page.md` §3），并额外把 `S.活动` 固定为服务端配置的活动名，不接受前端传入。

## 提交（路径 B：助手逐条写入）

1. 复述目标：`app_name=DEV`、`table_name=活动报名`、字段 `S.姓名 / S.联系方式 / S.活动`，并列出将写入的条数，征得用户确认。
2. 对 `rows` 逐条调用 `timus-runtime` 的 `apaas_add_record`，字段名用平台名（`S.姓名` 等）。
3. 返回格式：新增记录成功时工具文本为 `{"data":"reczz...","traceId":"-"}`，**`data` 字符串就是新记录 ID**；工具报错时文本含「错误码：<code>」，按 `unauthorized`（令牌无效/过期）、`forbidden`（无表权限）、`kits_lowcode_error_table_config_not_found`（表名/组织编码未配置）、`timeout` 等排查。
4. 只报告平台实际返回的记录 ID；失败的条目单独列出原因，不重试已成功的记录，不重复写入。
5. 提交后回执：活动名、成功条数、失败条数（联系方式在回执中可脱敏）。

## 通知

提交写入云端表即完成汇总。当前连接器无飞书发消息能力，不声称已发飞书消息；需主动推送时先接入飞书消息连接器。

## 隐私

联系方式属个人信息：仅用于本次报名登记，不写入日志、海报与公开文案；表单说明中包含收集用途与告知；网页路径的服务端日志只记状态码、错误码与记录 ID；本机回执中联系方式脱敏显示。
