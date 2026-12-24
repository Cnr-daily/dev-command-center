"""Run one Hermes model job and return only its final reply."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from . import config

PROJECT_ROOT = config.PROJECT_ROOT


class RunnerError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _clean_env() -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(Path.home()),
        "HERMES_HOME": os.environ.get("HERMES_HOME", str(Path.home() / ".hermes")),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "LC_ALL": os.environ.get("LANG", "C.UTF-8"),
        "TERM": "dumb",
    }
    for key in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _clean(text: str | None) -> str:
    value = (text or "").strip()
    value = re.sub(r"(?im)^session_id:.*$", "", value)
    value = re.sub(
        r"(?i)\b(api[_-]?key|token|secret|password)\b\s*[:=]\s*\S+",
        r"\1=<redacted>",
        value,
    )
    return value[: config.MAX_REPLY]


def _parse_reply(stdout: str) -> str:
    lines = []
    for line in (stdout or "").splitlines():
        if line.strip().startswith("session_id:"):
            break
        lines.append(line)
    reply = "\n".join(lines).strip()
    return (reply or _clean(stdout))[: config.MAX_REPLY]


def run_hermes(message: str) -> dict:
    """Run one model job and return the final reply plus model metadata."""
    text = (message or "").strip()
    if not text:
        raise RunnerError("empty_message", "Message is required.")
    if len(text) > config.MAX_MESSAGE:
        raise RunnerError(
            "message_too_long",
            f"Message is limited to {config.MAX_MESSAGE} characters.",
        )
    command = [
        config.HERMES_BIN,
        "chat",
        "-q",
        text,
        "-m",
        config.MODEL,
        "--reasoning",
        config.REASONING,
        "-Q",
        "--format",
        "text",
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=config.TIMEOUT,
            env=_clean_env(),
        )
    except subprocess.TimeoutExpired as error:
        raise RunnerError("timeout", "Hermes model call timed out.") from error
    except (FileNotFoundError, PermissionError) as error:
        raise RunnerError("hermes_unavailable", "Hermes is not available.") from error
    if completed.returncode != 0:
        detail = _clean(completed.stderr or completed.stdout)
        raise RunnerError("hermes_failed", detail or "Hermes model call failed.")
    return {
        "state": "ready",
        "reply": _parse_reply(completed.stdout),
        "model": config.MODEL,
        "reasoning": config.REASONING,
    }