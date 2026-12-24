"""Background worker for standalone model console jobs.

The queue is in memory and is lost on restart, matching the existing research
worker. One job runs at a time; the final reply is the only thing returned to
the client.
"""

from __future__ import annotations

import queue
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from . import config, runner, store

CHAT_DIR = Path(config.DEFAULT_CHAT_DIR)
_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()
_job_queue: queue.Queue[str] = queue.Queue()
_pending = 0
_worker_lock = threading.Lock()
_worker_started = False


class BusyError(RuntimeError):
    pass


def _build_prompt(history: str, context: str, message: str) -> str:
    if context:
        block = f"Context:\n{context}\n\n{message}"
        return f"{history}\n\n{block}" if history else block
    return f"{history}\n\n{message}" if history else message


def _worker_loop() -> None:
    global _pending
    while True:
        job_id = _job_queue.get()
        with _jobs_lock:
            job = _jobs.get(job_id)
        if job is None:
            with _jobs_lock:
                _pending = max(0, _pending - 1)
            _job_queue.task_done()
            continue
        job["state"] = "running"
        job["started"] = time.time()
        try:
            history = store.render_history(
                job["session_id"],
                max_chars=max(0, config.MAX_MESSAGE - len(job["message"]) - 80),
                chat_dir=CHAT_DIR,
            )
            store.append_message(job["session_id"], "user", job["message"], chat_dir=CHAT_DIR)
            result = runner.run_hermes(
                _build_prompt(history, job.get("context") or "", job["message"])
            )
            store.append_message(
                job["session_id"], "assistant", result["reply"], chat_dir=CHAT_DIR
            )
            job["state"] = "ready"
            job["reply"] = result["reply"]
            job["model"] = result["model"]
            job["reasoning"] = result["reasoning"]
        except Exception as error:
            job["state"] = "error"
            job["error"] = str(error)[:2000]
        finally:
            job["finished"] = time.time()
            with _jobs_lock:
                _pending = max(0, _pending - 1)
            _job_queue.task_done()


def _ensure_worker() -> None:
    global _worker_started
    with _worker_lock:
        if _worker_started:
            return
        _worker_started = True
    threading.Thread(
        target=_worker_loop,
        name="model-console-worker",
        daemon=True,
    ).start()


def start_job(
    message: str,
    session_id: str | None = None,
    context: str = "",
) -> str:
    global _pending
    text = (message or "").strip()
    if not text:
        raise ValueError("Message is required.")
    if len(text) > config.MAX_MESSAGE:
        raise ValueError(f"Message is limited to {config.MAX_MESSAGE} characters.")
    context_text = (context or "").strip()
    if len(context_text) > config.MAX_CONTEXT:
        context_text = context_text[: config.MAX_CONTEXT]
    session = store.normalize_session(session_id)
    with _jobs_lock:
        if _pending >= config.MAX_PENDING:
            raise BusyError("The model runtime is busy; try again shortly.")
        job_id = uuid.uuid4().hex
        _jobs[job_id] = {
            "id": job_id,
            "state": "queued",
            "message": text,
            "context": context_text,
            "session_id": session,
            "chat_file": str(store.chat_path(session, CHAT_DIR)),
            "created": time.time(),
            "started": None,
            "finished": None,
            "reply": None,
            "error": None,
            "model": None,
            "reasoning": None,
        }
        _pending += 1
    _ensure_worker()
    _job_queue.put(job_id)
    return job_id


def status(job_id: str) -> dict | None:
    with _jobs_lock:
        job = _jobs.get(job_id or "")
        if job is None:
            return None
        snapshot = {
            "id": job["id"],
            "state": job["state"],
            "elapsed": round(
                max(0.0, (job["finished"] or time.time()) - job["created"]), 1
            ),
            "session_id": job["session_id"],
            "chat_file": job["chat_file"],
            "chat_tokens": store.file_tokens_from_path(job["chat_file"]),
            "context": job.get("context") or "",
        }
        if job["state"] == "ready":
            snapshot["reply"] = job["reply"]
            snapshot["model"] = job["model"]
            snapshot["reasoning"] = job["reasoning"]
        elif job["state"] == "error":
            snapshot["error"] = job["error"]
    return snapshot


def jobs(limit: int = config.MAX_JOB_LIST) -> list[dict[str, Any]]:
    with _jobs_lock:
        items = sorted(
            _jobs.values(),
            key=lambda item: item["created"],
            reverse=True,
        )[: max(0, limit)]
        return [
            {
                "id": job["id"],
                "state": job["state"],
                "created": job["created"],
                "elapsed": round(
                    max(0.0, (job["finished"] or time.time()) - job["created"]), 1
                ),
                "session_id": job["session_id"],
                "model": job.get("model"),
                "reasoning": job.get("reasoning"),
                "error": job.get("error"),
            }
            for job in items
        ]


def worker_state() -> str:
    with _jobs_lock:
        running = any(job["state"] == "running" for job in _jobs.values())
        if running:
            return "running"
        if _pending > 0:
            return "queued"
        return "idle" if _worker_started else "stopped"


def pending_count() -> int:
    with _jobs_lock:
        return _pending


def hermes_available() -> bool:
    binary = config.HERMES_BIN
    if Path(binary).is_absolute():
        return Path(binary).is_file()
    return shutil.which(binary) is not None