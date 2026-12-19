#!/usr/bin/env python3
"""CSP 转发器薄封装：统一实现在 timus-app-data/scripts/relay_core.py。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "timus-app-data" / "scripts"))
from relay_core import main  # noqa: E402

if __name__ == "__main__":
    main()
