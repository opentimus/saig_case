# 活动策划专家

[Agent](agents/grace-timus-expert.md) 输入主题，输出策划案、宣传文案、海报与报名表；报名信息经连接器写入云端「活动报名」表。

- [活动策划](skills/event-planning/SKILL.md)：策划案模板、分渠道文案规范、海报规范（ImageGen）、报名表 schema 与校验脚本。
- [数据工具](skills/timus-app-data/SKILL.md)：语义包（`references/timus-team.yaml`：DEV 应用 / 活动报名表 / S.姓名、S.联系方式、S.活动）与本地校验脚本。

依赖连接器 `timus-runtime`（元数据读写，`apaas_*`）。表单提交后写入云端表即完成汇总；当前连接器无飞书发消息能力，主动飞书推送需另行接入飞书消息连接器。

Python ≥ 3.9，运行仅需标准库。测试：`python3 -m unittest discover -s tests -v`。
