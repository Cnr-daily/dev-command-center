"""Session transcript storage for the model console.

The project already keeps JSONL transcripts for its R&D chat. This module uses
that store with a model-specific directory so the console never reads trading
sessions and never writes trading transcripts.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..modules.trading_terminal import chat_store
from . import config


def normalize_session(session_id: str | None) -> str:
    return chat_store.normalize_session(session_id)


def append_message(
    session_id: str,
    role: str,
    content: str,
    chat_dir: str | Path | None = None,
) -> Path:
    return chat_store.append_message(
        session_id,
        role,
        content,
        chat_dir or config.DEFAULT_CHAT_DIR,
    )


def read_messages(
    session_id: str,
    chat_dir: str | Path | None = None,
) -> list[dict[str, Any]]:
    return chat_store.read_messages(session_id, chat_dir or config.DEFAULT_CHAT_DIR)


def render_history(
    session_id: str,
    max_chars: int = chat_store.HISTORY_CHARS,
    chat_dir: str | Path | None = None,
) -> str:
    return chat_store.render_history(
        session_id,
        max_chars=max_chars,
        chat_dir=chat_dir or config.DEFAULT_CHAT_DIR,
    )


def file_tokens_from_path(path: str | Path) -> int:
    return chat_store.file_tokens_from_path(path)


def chat_path(session_id: str, chat_dir: str | Path | None = None) -> Path:
    return chat_store.chat_path(session_id, chat_dir or config.DEFAULT_CHAT_DIR)