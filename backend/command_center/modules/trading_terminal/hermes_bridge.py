"""Background bridge to a local Hermes research worker.

The worker runs one Hermes CLI process per chat job using the solar-mini-4-5
model and ultra reasoning. It is a local research assistant: the Flask app does
not expose a shell, and the job result is the final reply only.
"""

from __future__ import annotations

import os
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from . import chat_compactor, chat_store

PROJECT_ROOT = Path(__file__).resolve().parents[4]
MODEL = os.environ.get("TRADING_HERMES_MODEL", "upstage/solar-mini-4-5:free")
REASONING = os.environ.get("TRADING_HERMES_REASONING", "ultra")
SKILL_NAMES = (
    "trading-trade-brain",
    "trading-market-research",
    "trading-price-monitor",
    "trading-pair-discovery",
    "trading-backtest-stress",
    "trading-risk-audit",
)
SKILLS_ARG = ",".join(SKILL_NAMES)
TIMEOUT = int(os.environ.get("TRADING_HERMES_TIMEOUT", "120"))
MAX_MESSAGE = 8000
MAX_CONTEXT = 8000
MAX_REPLY = 12000
MAX_PENDING = 20

_jobs = {}
_jobs_lock = threading.Lock()
_job_queue = queue.Queue()
_pending = 0
_worker_lock = threading.Lock()
_worker_started = False
_compactor_lock = threading.Lock()
_compactor: chat_compactor.ChatCompactor | None = None


class HermesError(RuntimeError):
    pass


def _clean_env():
    home = Path.home()
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "HERMES_HOME": os.environ.get("HERMES_HOME", str(home / ".hermes")),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "LC_ALL": os.environ.get("LC_ALL", os.environ.get("LANG", "C.UTF-8")),
        "TERM": os.environ.get("TERM", "dumb"),
    }
    for key in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _hermes_bin():
    return os.environ.get("HERMES_BIN") or shutil.which("hermes") or ""


def _clean(text):
    text = (text or "").strip()
    text = re.sub(r"(?im)^session_id:.*$", "", text)
    text = re.sub(r"(?i)\b(api[_-]?key|token|secret|password)\b\s*[:=]\s*\S+", r"\1=<redacted>", text)
    return text[:MAX_REPLY]


def _parse_reply(stdout):
    lines = []
    for line in (stdout or "").splitlines():
        if line.strip().startswith("session_id:"):
            break
        lines.append(line)
    reply = "\n".join(lines).strip()
    return (reply or _clean(stdout))[:MAX_REPLY]


def run_research(message):
    """Run one Hermes research job and return its final reply."""
    text = (message or "").strip()
    if not text:
        raise ValueError("Message is required.")
    if len(text) > MAX_MESSAGE:
        raise ValueError(f"Message is limited to {MAX_MESSAGE} characters.")
    binary = _hermes_bin()
    if not binary:
        raise HermesError("Hermes is not available.")
    command = [
        binary,
        "chat",
        "-q",
        text,
        "-m",
        MODEL,
        "--reasoning",
        REASONING,
        "-Q",
        "--format",
        "text",
        "-s",
        SKILLS_ARG,
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            env=_clean_env(),
        )
    except subprocess.TimeoutExpired as error:
        raise HermesError("Hermes research timed out.") from error
    except FileNotFoundError as error:
        raise HermesError("Hermes is not available.") from error
    if completed.returncode != 0:
        detail = _clean(completed.stderr or completed.stdout)
        raise HermesError(detail or "Hermes research failed.")
    return {
        "state": "ready",
        "reply": _parse_reply(completed.stdout),
        "model": MODEL,
        "reasoning": REASONING,
        "skills": list(SKILL_NAMES),
    }


def _trim_reply(prompt: str) -> str:
    """Model call used by the background chat compactor."""
    return run_research(prompt).get("reply", "")


def _ensure_compactor() -> None:
    global _compactor
    with _compactor_lock:
        if _compactor is None:
            _compactor = chat_compactor.ChatCompactor(trim_model=_trim_reply)
            _compactor.start()


def _worker_loop():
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
            history = chat_store.render_history(
                job["session_id"],
                max_chars=max(0, MAX_MESSAGE - len(job["message"]) - 80),
            )
            chat_store.append_message(job["session_id"], "user", job["message"])
            context = job.get("context") or ""
            if context:
                prompt = (
                    f"{history}\n\nDesk context:\n{context}\n\n{job['message']}"
                    if history
                    else f"Desk context:\n{context}\n\n{job['message']}"
                )
            else:
                prompt = f"{history}\n\n{job['message']}" if history else job["message"]
            result = run_research(prompt)
            reply = result["reply"]
            chat_store.append_message(job["session_id"], "assistant", reply)
            job["state"] = "ready"
            job["reply"] = reply
            job["model"] = result["model"]
            job["reasoning"] = result["reasoning"]
        except Exception as error:  # keep the worker alive for the next chat
            job["state"] = "error"
            job["error"] = _clean(str(error))[:2000]
        finally:
            job["finished"] = time.time()
            with _jobs_lock:
                _pending = max(0, _pending - 1)
            _job_queue.task_done()


def _ensure_worker():
    global _worker_started
    with _worker_lock:
        if _worker_started:
            return
        _worker_started = True
    threading.Thread(target=_worker_loop, daemon=True).start()


def start_job(message, session_id: str | None = None, context: str = ""):
    global _pending
    text = (message or "").strip()
    if not text:
        raise ValueError("Message is required.")
    if len(text) > MAX_MESSAGE:
        raise ValueError(f"Message is limited to {MAX_MESSAGE} characters.")
    context_text = (context or "").strip()
    if len(context_text) > MAX_CONTEXT:
        context_text = context_text[:MAX_CONTEXT]
    session = chat_store.normalize_session(session_id)
    chat_file = chat_store.chat_path(session)
    with _jobs_lock:
        if _pending >= MAX_PENDING:
            raise RuntimeError("The research is busy; try again shortly.")
        job_id = uuid.uuid4().hex
        job = {
            "id": job_id,
            "state": "queued",
            "message": text,
            "context": context_text,
            "session_id": session,
            "chat_file": str(chat_file),
            "created": time.time(),
            "started": None,
            "finished": None,
            "reply": None,
            "error": None,
        }
        _jobs[job_id] = job
        _pending += 1
    _ensure_worker()
    _ensure_compactor()
    _job_queue.put(job_id)
    return job_id


def status(job_id):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            return None
        snapshot = {
            "id": job["id"],
            "state": job["state"],
            "elapsed": round(max(0.0, (job["finished"] or time.time()) - job["created"]), 1),
            "session_id": job["session_id"],
            "chat_file": job["chat_file"],
            "chat_tokens": chat_store.file_tokens_from_path(job["chat_file"]),
            "context": job.get("context") or "",
        }
        if job["state"] == "ready":
            snapshot["reply"] = job["reply"]
            snapshot["model"] = MODEL
            snapshot["reasoning"] = REASONING
        elif job["state"] == "error":
            snapshot["error"] = job["error"]
    return snapshot