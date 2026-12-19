# kary-timus-expert / Kary 凯瑞

快速打开主数据管理页：运行 `python3 skills/timus-app-data/scripts/open_page.py customer --serve`，在内置浏览器打开返回的 url。本机预览服务复用 127.0.0.1:48763。

助手通过 `timus-runtime` 的 `apaas_*` 读写。页面直连网关或经本机转发，只有查询可自动重试。

- `agents/kary-timus-expert.md`：铁律、写入约定、单条与确认规则、路由。
- `skills/timus-app-data/`：`open_page.py` 一条命令出页面（语义包 + 凭证 + 转发器 + 自检）、`data_tool.py` 查字段映射、`csp_relay.py` 预览转发。
- `skills/customer-project-cards/`：渠道 / 客户 / 客户详情三层卡片页，弹框表单维护，一个客户可连续建多个项目。

Python ≥ 3.9，纯标准库。后端测试 `python3 -m unittest discover -s tests -v`，页面测试 `node --test tests/test_cards.js`（Node.js 18+）；打包 `zip -r kary-timus-expert.zip . -x '*.DS_Store' '.git/*' '**/__pycache__/*' 'tests/*'`。
