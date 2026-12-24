"""Configuration for the standalone model console runtime."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_CHAT_DIR = Path(
    os.environ.get("MODEL_CHAT_DIR", str(BACKEND_DIR / "model" / "chat"))
)

MODEL = os.environ.get("MODEL_DASHBOARD_MODEL", "upstage/solar-mini-4-5:free")
REASONING = os.environ.get("MODEL_DASHBOARD_REASONING", "ultra")
HERMES_BIN = os.environ.get("HERMES_BIN") or shutil.which("hermes") or "hermes"
TIMEOUT = int(os.environ.get("MODEL_DASHBOARD_TIMEOUT", "120"))

MAX_MESSAGE = 8000
MAX_CONTEXT = 8000
MAX_REPLY = 12000
MAX_PENDING = 20
MAX_JOB_LIST = 20