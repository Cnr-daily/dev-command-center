"""Background compactor for temporary R&D chat transcripts.

When a session transcript reaches the token threshold, the model trims it three
times. Each trim is logged; after the third trim the file is cleared. The trim
model receives the transcript in bounded chunks so large files do not exceed the
Hermes CLI message limit.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from . import chat_store


class ChatCompactor:
    def __init__(
        self,
        trim_model: Callable[[str], str],
        chat_dir: str | Path | None = None,
        max_tokens: int = chat_store.MAX_FILE_TOKENS,
        trims_before_clear: int = chat_store.TRIMS_BEFORE_CLEAR,
        interval: float = chat_store.COMPACT_INTERVAL,
    ) -> None:
        self.trim_model = trim_model
        self.chat_dir = Path(chat_dir or chat_store.DEFAULT_CHAT_DIR)
        self.max_tokens = max_tokens
        self.trims_before_clear = trims_before_clear
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._loop,
                name="hermes-chat-compactor",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                self._tick()
            except Exception:
                continue

    def _tick(self) -> None:
        for path in chat_store.iter_chat_files(self.chat_dir):
            if chat_store.file_tokens_from_path(path) >= self.max_tokens:
                self.compact_file(path)

    def compact_file(self, path: str | Path) -> None:
        target = Path(path)
        for trim in range(1, self.trims_before_clear + 1):
            content = chat_store.read_chat_file(target)
            if not content.strip():
                break
            transcript = self._trim_with_model(content)
            chat_store.write_chat_file(target, transcript)
            chat_store.log_compaction(
                "trim",
                target.stem,
                trim=trim,
                tokens=chat_store.token_estimate(transcript),
                path=target,
                chat_dir=self.chat_dir,
            )
        chat_store.clear_chat_file(target)
        chat_store.log_compaction(
            "clear",
            target.stem,
            tokens=0,
            path=target,
            chat_dir=self.chat_dir,
        )

    def _trim_with_model(self, content: str) -> str:
        chunks = [
            content[index : index + chat_store.COMPACT_CHARS]
            for index in range(0, len(content), chat_store.COMPACT_CHARS)
        ]
        parts: list[str] = []
        for chunk in chunks:
            prompt = (
                "Trim this temporary R&D chat transcript to its essential facts, "
                "decisions, and open questions. Return only the trimmed transcript, "
                "without reasoning, tool calls, or secrets.\n\n" + chunk
            )
            reply = self.trim_model(prompt)
            parts.append((reply or "").strip())
        return "\n\n".join(part for part in parts if part)