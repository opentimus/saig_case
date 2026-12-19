#!/usr/bin/env python3
"""生成预览页面用的本机凭证文件 timus-cred.js（与页面同目录，权限 600）。

凭证来源优先级：环境变量 → 连接器 .env.local → ~/.workbuddy/mcp.json。
页面本身不含令牌与网关地址，可安全分享；删除 timus-cred.js 后页面自动降为只读。
凭证文件不得留在 git 仓库内：检测到 .git 时拒绝写入（--force 可绕过）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cred_util import DEFAULT_RELAY_PORT, cred_path, write_cred


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 timus-cred.js 本机凭证文件（600，勿分享）")
    parser.add_argument("--dir", required=True, help="输出目录（须与页面同目录）")
    parser.add_argument("--relay-port", type=int, default=DEFAULT_RELAY_PORT, help="CSP 转发器端口")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的凭证文件并在 git 仓库内写入")
    args = parser.parse_args()

    out_dir = Path(args.dir).expanduser().resolve()
    if not out_dir.is_dir():
        raise SystemExit("输出目录不存在：{}".format(out_dir))
    try:
        result = write_cred(cred_path(out_dir), args.relay_port,
                            overwrite=args.force, allow_git=args.force)
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc))
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
