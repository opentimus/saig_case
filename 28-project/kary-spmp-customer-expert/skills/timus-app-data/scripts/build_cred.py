#!/usr/bin/env python3
"""连接器配置解析与预览页凭证正文。

凭证来源优先级：环境变量 → 连接器 .env.local → ~/.workbuddy/mcp.json。
页面本身不含令牌与网关地址，可安全分享；删除 timus-cred.js 后页面自动降为只读。
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

DEFAULT_PORT = 47831
ENV_FILE = Path.home() / ".workbuddy/mcp-servers/timus-runtime-connector/.env.local"
MCP_FILE = Path.home() / ".workbuddy/mcp.json"


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def read_connector() -> dict[str, str]:
    """连接器配置：环境变量 → 连接器 .env.local → ~/.workbuddy/mcp.json。"""
    sources: list[dict[str, str]] = [dict(os.environ), read_env_file(ENV_FILE)]
    if MCP_FILE.exists():
        servers = json.loads(MCP_FILE.read_text(encoding="utf-8")).get("mcpServers", {})
        sources.append(servers.get("timus-runtime", {}).get("env", {}))
    for source in sources:
        base = str(source.get("API_BASE_URL") or "").strip()
        if base:
            return {"base": base.rstrip("/"), "token": str(source.get("CLIENT_TOKEN") or "").strip()}
    raise ValueError("未解析到连接器配置（API_BASE_URL / CLIENT_TOKEN）")


def cred_text(relay_port: int = DEFAULT_PORT, config: dict[str, str] | None = None) -> str:
    """timus-cred.js 正文；令牌缺失时在此抛错，避免写出半成品页面。"""
    config = config or read_connector()
    if not config["token"]:
        raise ValueError("未解析到连接器令牌（CLIENT_TOKEN）")
    return (
        "/* timus-cred.js —— 本机凭证文件，请勿分享 / 勿上传任何仓库或网盘。\n"
        "   由 open_page.py 于 {} 生成；与页面放在同一目录即可自动生效。\n"
        "   删除本文件后页面自动降为只读预览模式。*/\n".format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        + "window.__TIMUS_CRED__ = {\n"
        + "  apiBase: {},\n".format(json.dumps(config["base"]))
        + "  token: {},\n".format(json.dumps(config["token"]))
        + "  relay: {}\n".format(json.dumps("http://127.0.0.1:{}/relay".format(relay_port)))
        + "};\n")
