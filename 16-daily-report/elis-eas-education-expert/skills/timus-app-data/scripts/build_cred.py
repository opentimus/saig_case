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
import stat
import sys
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
    """连接器配置：环境变量 → 连接器 .env.local → ~/.workbuddy/mcp.json。"""
    source = os.environ
    if not source.get("API_BASE_URL", "").strip():
        source = read_env_file(ENV_FILE)
    if not source.get("API_BASE_URL", "").strip() and MCP_FILE.exists():
        servers = json.loads(MCP_FILE.read_text(encoding="utf-8")).get("mcpServers", {})
        source = servers.get("timus-runtime", {}).get("env", {})
    base = str(source.get("API_BASE_URL") or "").strip()
    if base:
        return {"base": base.rstrip("/"), "token": str(source.get("CLIENT_TOKEN") or "").strip()}
    raise SystemExit("未解析到连接器配置（API_BASE_URL / CLIENT_TOKEN）")


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 timus-cred.js 本机凭证文件（600，勿分享）")
    parser.add_argument("--dir", required=True, help="输出目录（须与页面同目录）")
    parser.add_argument("--relay-port", type=int, default=None,
                        help="可选：写入本机转发器端口（不传则页面直连网关，无需转发器）")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的凭证文件")
    args = parser.parse_args()

    result = write_cred(Path(args.dir), args.force, args.relay_port)
    print(json.dumps(result, ensure_ascii=False))
    return 0


def write_cred(out_dir: Path, force: bool, relay_port=None, config=None) -> dict:
    out_dir = out_dir.expanduser().resolve()
    if not out_dir.is_dir():
        raise SystemExit("输出目录不存在：{}".format(out_dir))
    if not force and any((parent / ".git").exists() for parent in (out_dir, *out_dir.parents)):
        raise SystemExit("输出目录位于 git 仓库内，凭证可能被提交；请改用临时目录或加 --force：{}".format(out_dir))
    target = out_dir / "timus-cred.js"
    if target.exists() and not force:
        raise SystemExit("凭证文件已存在，如需覆盖请加 --force：{}".format(target))

    # 重新生成页面时保留已有的 relay 地址（由 csp_relay.py 回写，端口顺延后仍然有效）
    existing_relay = ""
    if target.exists():
        try:
            match = re.search(r'\brelay\s*:\s*("(?:[^"\\]|\\.)*")',
                              target.read_text(encoding="utf-8"))
            if match:
                existing_relay = str(json.loads(match.group(1)))
        except (OSError, json.JSONDecodeError):
            existing_relay = ""

    config = config or read_connector()
    if not config["token"]:
        raise SystemExit("未解析到连接器令牌（CLIENT_TOKEN）")
    host = re.sub(r"^https?://", "", config["base"]).split("/")[0]
    # relay 优先用显式端口；否则沿用旧文件里的值（csp_relay.py 启动时回写），都没有则直连网关
    relay = ("http://127.0.0.1:{}/relay".format(relay_port) if relay_port
             else existing_relay)

    entries = ['  apiBase: {}'.format(json.dumps(config["base"])),
               '  token: {}'.format(json.dumps(config["token"]))]
    if relay:
        entries.append('  relay: {}'.format(json.dumps(relay)))

    content = (
        "/* timus-cred.js —— 本机凭证文件，请勿分享 / 勿上传任何仓库或网盘。\n"
        "   由 build_cred.py 于 {} 生成；与页面放在同一目录即可自动生效。\n"
        "   删除本文件后页面自动降为只读预览模式。*/\n".format(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        + "window.__TIMUS_CRED__ = {\n"
        + ",\n".join(entries)
        + "\n};\n"
    )
    target.write_text(content, encoding="utf-8")
    os.chmod(target, stat.S_IRUSR | stat.S_IWUSR)

    return {
        "cred": str(target),
        "host": host,
        "relay": relay or None,
        "token_chars": len(config["token"]),
        "mode": "600",
    }


if __name__ == "__main__":
    sys.exit(main())
