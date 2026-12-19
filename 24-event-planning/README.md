# 活动策划专家

[Agent](agents/grace-timus-expert.md) 输入主题，输出策划案、宣传文案、海报与报名登记页；报名信息经连接器写入云端「活动报名」表。

- [活动策划](skills/event-planning/SKILL.md)：策划案模板、分渠道文案规范、海报规范（ImageGen）、报名表 schema、报名登记页规范（`references/registration-page.md`）与零依赖提交服务模板（`assets/registration-server/server.js`）、校验脚本。
- [数据工具](skills/timus-app-data/SKILL.md)：语义包（`references/timus-team.yaml`：DEV 应用 / 活动报名表 / S.姓名、S.联系方式、S.活动）与本地校验脚本。

报名两条路径：① 报名登记页 `output/报名表-<活动名>.html` 由 `server/server.js` 托管（`ACTIVITY='<活动名>' node server/server.js`，默认 `http://127.0.0.1:8787/`），点提交即经 `timus-runtime` 连接器 `apaas_add_record` 直写云端表并回显记录 ID；② 对话里收到的名单先校验、确认后逐条写入。服务只绑本机 `127.0.0.1`，凭据由本机连接器 `--local-env` 读取，不进入页面、后端源码或日志；未部署前不得声称已对外发布。

依赖连接器 `timus-runtime`（元数据读写，`apaas_*`）。表单提交后写入云端表即完成汇总；当前连接器无飞书发消息能力，主动飞书推送需另行接入飞书消息连接器。

Python ≥ 3.9（校验/数据脚本，仅标准库）；报名后端需 Node ≥ 18（零依赖）。测试：`python3 -m unittest discover -s tests -v`。
