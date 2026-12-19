#!/usr/bin/env python3
"""连接器配置统一读取：环境变量 → 连接器 .env.local → ~/.workbuddy/mcp.json。

所有脚本、生成器与转发器共用本模块，避免三处各自解析导致行为漂移。
令牌只在内存中返回，任何异常信息都不含令牌。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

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
    """返回 {"base": 网关根地址, "token": 个人令牌}；缺配置抛 RuntimeError。"""
    sources: list[dict[str, str]] = [dict(os.environ), read_env_file(ENV_FILE)]
    if MCP_FILE.exists():
        try:
            servers = json.loads(MCP_FILE.read_text(encoding="utf-8")).get("mcpServers", {})
        except (OSError, ValueError):
            servers = {}
        sources.append(servers.get("timus-runtime", {}).get("env", {}))
    for source in sources:
        base = str(source.get("API_BASE_URL") or "").strip().rstrip("/")
        if base:
            return {"base": base, "token": str(source.get("CLIENT_TOKEN") or "").strip()}
    raise RuntimeError("未解析到连接器配置（API_BASE_URL / CLIENT_TOKEN）")
