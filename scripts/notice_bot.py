#!/usr/bin/env python3
"""Run the Hermes paper-notice bot without setting PYTHONPATH."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from backend.command_center.modules.trading_terminal.notice_bot import main

if __name__ == "__main__":
    raise SystemExit(main())