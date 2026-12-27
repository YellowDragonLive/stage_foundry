"""允许通过 `python -m stage_foundry` 调用工坊 CLI。"""
from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
