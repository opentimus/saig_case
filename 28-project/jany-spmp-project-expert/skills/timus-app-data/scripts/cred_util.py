#!/usr/bin/env python3
"""凭证文件生成与敏感信息检测，供两个页面生成器共用。

timus-cred.js 含明文令牌，权限 600；默认拒绝写入 git 仓库，防止随仓库提交。
页面 HTML 本身不含令牌与网关域名，可安全分享；cred 文件须单独保管。
"""
from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path

from timus_config import read_connector

DEFAULT_RELAY_PORT = 47832
CRED_NAME = "timus-cred.js"


def git_root(out_dir: Path) -> Path | None:
    """返回最近的 git 仓库根目录；家目录级仓库（dotfiles）不算项目仓库。"""
    resolved = Path(out_dir).expanduser().resolve()
    home = Path.home().resolve()
    for parent in (resolved, *resolved.parents):
        if (parent / ".git").exists():
            return None if parent == home else parent
    return None


def assert_no_leak(rendered: str, config: dict[str, str]) -> None:
    """页面实例命中令牌明文或网关域名即中止。"""
    host = re.sub(r"^https?://", "", config["base"]).split("/")[0]
    leaked = [key for key, value in (("CLIENT_TOKEN", config["token"]),
                                     ("API_BASE_URL", host))
              if value and value in rendered]
    if leaked:
        raise ValueError("页面含敏感信息，已中止：{}".format(", ".join(leaked)))


def cred_path(directory: Path) -> Path:
    return Path(directory).expanduser().resolve() / CRED_NAME


def credential_script(config: dict, relay_port: int) -> str:
    if not config["token"]:
        raise ValueError("未解析到连接器令牌（CLIENT_TOKEN）")
    data = {"apiBase": config["base"], "token": config["token"],
            "relay": f"http://127.0.0.1:{relay_port}/relay"}
    return "/* 本机凭证，禁止分享或提交 */\nwindow.__TIMUS_CRED__ = " + json.dumps(data) + ";\n"


def write_cred(target: Path, relay_port: int = DEFAULT_RELAY_PORT, *,
               overwrite: bool = True, allow_git: bool = False) -> dict[str, object]:
    """写 600 凭证文件。生成器默认覆盖同名文件，但仍拒绝 git 仓库。"""
    path = Path(target).expanduser().resolve()
    root = None if allow_git else git_root(path.parent)
    if root:
        raise ValueError("输出目录位于 git 仓库内（{}），凭证可能被提交；请改用非仓库目录：{}".format(root, path.parent))
    if path.exists() and not overwrite:
        raise ValueError("凭证文件已存在，如需覆盖请传 overwrite=True：{}".format(path))
    config = read_connector()
    content = credential_script(config, relay_port)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    return {"cred": str(path), "mode": "600", "relay": f"http://127.0.0.1:{relay_port}/relay",
            "host": re.sub(r"^https?://", "", config["base"]).split("/")[0],
            "token_chars": len(config["token"])}
