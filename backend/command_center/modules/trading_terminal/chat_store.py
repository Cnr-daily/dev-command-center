"""Temporary per-session R&D chat transcript store.

The file is JSONL of user/assistant messages only. It is never a transcript of
model reasoning: the bridge persists the user turn and the final Hermes reply,
then asks the model to review the rendered transcript on the next turn.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[3]
DEFAULT_CHAT_DIR = Path(os.environ.get("TRADING_CHAT_DIR", str(BACKEND_DIR / "trading" / "chat")))
MAX_FILE_TOKENS = 208_000
TRIMS_BEFORE_CLEAR = 3
COMPACT_INTERVAL = 5.0
HISTORY_CHARS = 6000
COMPACT_CHARS = 6000
SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$")
LOCK = threading.RLock()
_TOKENIZER: Any = None


def _tokenizer() -> Any:
    global _TOKENIZER
    if _TOKENIZER is None:
        try:
            import tiktoken

            _TOKENIZER = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _TOKENIZER = False
    return _TOKENIZER


def token_estimate(text: str) -> int:
    """Approximate token count; use tiktoken when available, else 4 chars/token."""
    tokenizer = _tokenizer()
    if tokenizer is not False:
        try:
            return len(tokenizer.encode(text or ""))
        except Exception:
            pass
    return max(1, len(text or "") // 4)


def _ensure_dir(chat_dir: Path) -> Path:
    chat_dir.mkdir(parents=True, exist_ok=True)
    return chat_dir


def normalize_session(session_id: str | None) -> str:
    value = (session_id or "").strip()
    if SESSION_RE.fullmatch(value):
        return value
    return uuid.uuid4().hex


def chat_path(session_id: str | None, chat_dir: str | Path | None = None) -> Path:
    directory = _ensure_dir(Path(chat_dir or DEFAULT_CHAT_DIR))
    return directory / f"{normalize_session(session_id)}.jsonl"


def _line(ts: str, role: str, content: str) -> str:
    return json.dumps({"ts": ts, "role": role, "content": content}, ensure_ascii=False) + "\n"


def append_message(
    session_id: str,
    role: str,
    content: str,
    chat_dir: str | Path | None = None,
) -> Path:
    if role not in {"user", "assistant", "system"}:
        raise ValueError("Chat role must be user, assistant, or system.")
    path = chat_path(session_id, chat_dir)
    with LOCK:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(_line(time.strftime("%Y-%m-%dT%H:%M:%S%z"), role, content))
    return path


def read_messages(session_id: str, chat_dir: str | Path | None = None) -> list[dict[str, Any]]:
    path = chat_path(session_id, chat_dir)
    if not path.exists():
        return []
    messages: list[dict[str, Any]] = []
    with LOCK:
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict) and item.get("role") in {"user", "assistant", "system"}:
                messages.append(item)
    return messages


def render_history(
    session_id: str,
    max_chars: int = HISTORY_CHARS,
    chat_dir: str | Path | None = None,
) -> str:
    """Render the newest conversation slice the model should review."""
    messages = read_messages(session_id, chat_dir)
    selected: list[dict[str, Any]] = []
    total = 0
    for message in reversed(messages):
        piece = f"{message.get('role', 'user').capitalize()}: {message.get('content', '')}\n"
        if selected and total + len(piece) > max_chars:
            break
        selected.insert(0, message)
        total += len(piece)
    return "".join(
        f"{message.get('role', 'user').capitalize()}: {message.get('content', '')}\n"
        for message in selected
    )


def file_tokens_from_path(path: str | Path) -> int:
    try:
        return token_estimate(Path(path).read_text(encoding="utf-8"))
    except OSError:
        return 0


def file_tokens(session_id: str, chat_dir: str | Path | None = None) -> int:
    return file_tokens_from_path(chat_path(session_id, chat_dir))


def iter_chat_files(chat_dir: str | Path | None = None) -> list[Path]:
    directory = Path(chat_dir or DEFAULT_CHAT_DIR)
    if not directory.exists():
        return []
    return sorted(path for path in directory.glob("*.jsonl") if path.is_file())


def read_chat_file(path: str | Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return ""


def write_chat_file(path: str | Path, transcript: str) -> None:
    """Replace a transcript with a single assistant JSONL line (compaction)."""
    with LOCK:
        Path(path).write_text(
            _line(time.strftime("%Y-%m-%dT%H:%M:%S%z"), "assistant", transcript),
            encoding="utf-8",
        )


def clear_chat_file(path: str | Path) -> None:
    with LOCK:
        Path(path).write_text("", encoding="utf-8")


def log_compaction(
    event: str,
    session_id: str,
    *,
    trim: int | None = None,
    tokens: int | None = None,
    path: str | Path | None = None,
    chat_dir: str | Path | None = None,
) -> None:
    directory = _ensure_dir(Path(chat_dir or DEFAULT_CHAT_DIR))
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "event": event,
        "session_id": session_id,
        "trim": trim,
        "tokens": tokens,
        "file": str(Path(path)) if path else None,
    }
    with LOCK:
        with (directory / "compactions.log").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")