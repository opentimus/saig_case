#!/usr/bin/env python3
"""生成预览页面用的本机凭证文件 timus-cred.js（与页面同目录，权限 600）。

凭证来源优先级：环境变量 → 连接器 .env.local → ~/.workbuddy/mcp.json。
页面本身不含令牌与网关地址，可安全分享；删除 timus-cred.js 后页面自动降为只读。
凭证文件不得留在 git 仓库内：检测到 .git 时拒绝写入（--force 可绕过）。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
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
    raise SystemExit("未解析到连接器配置（API_BASE_URL / CLIENT_TOKEN）")


def write_cred(out_dir: Path, relay_port: int, force: bool) -> dict[str, str | int]:
    """写凭证文件；失败抛 SystemExit，由调用方决定如何呈现。"""
    out_dir = out_dir.expanduser().resolve()
    if not out_dir.is_dir():
        raise SystemExit("输出目录不存在：{}".format(out_dir))
    if not force and any((parent / ".git").exists() for parent in (out_dir, *out_dir.parents)):
        raise SystemExit("输出目录位于 git 仓库内，凭证可能被提交；请改用临时目录或加 --force：{}".format(out_dir))
    target = out_dir / "timus-cred.js"
    if target.exists() and not force:
        raise SystemExit("凭证文件已存在，如需覆盖请加 --force：{}".format(target))

    config = read_connector()
    if not config["token"]:
        raise SystemExit("未解析到连接器令牌（CLIENT_TOKEN）")
    host = re.sub(r"^https?://", "", config["base"]).split("/")[0]
    relay = "http://127.0.0.1:{}/relay".format(relay_port)

    content = (
        "/* timus-cred.js —— 本机凭证文件，请勿分享 / 勿上传任何仓库或网盘。\n"
        "   由 build_cred.py 于 {} 生成；与页面放在同一目录即可自动生效。\n"
        "   删除本文件后页面自动降为只读预览模式。*/\n".format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        + "window.__TIMUS_CRED__ = {\n"
        + "  apiBase: {},\n".format(json.dumps(config["base"]))
        + "  token: {},\n".format(json.dumps(config["token"]))
        + "  relay: {}\n".format(json.dumps(relay))
        + "};\n"
    )
    from pack_lib import atomic_write
    if target.is_symlink():
        raise SystemExit("凭证文件不能是符号链接")
    atomic_write(str(target), content)

    return {
        "cred": str(target),
        "host": host,
        "relay": relay,
        "token_chars": len(config["token"]),
        "mode": "600",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 timus-cred.js 本机凭证文件（600，勿分享）")
    parser.add_argument("--dir", required=True, help="输出目录（须与页面同目录）")
    parser.add_argument("--relay-port", type=int, default=DEFAULT_PORT, help="CSP 转发器端口")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的凭证文件")
    args = parser.parse_args()
    print(json.dumps(write_cred(Path(args.dir), args.relay_port, args.force), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
