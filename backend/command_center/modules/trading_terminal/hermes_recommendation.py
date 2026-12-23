"""Background Hermes jobs that produce structured paper order recommendations.

The job queue is deliberately separate from the chat queue: a recommendation is
one-shot, parsed into a validated order, and never executed by this service.
"""

from __future__ import annotations

import queue
import threading
import time
import uuid
from datetime import datetime, timezone

from . import hermes_bridge
from .hermes_bridge import _clean, run_research
from .recommendation_parsing import parse_recommendation

MAX_PENDING = 4

_LOCK = threading.Lock()
_JOBS = {}
_QUEUE = queue.Queue()
_PENDING = 0
_WORKER_LOCK = threading.Lock()
_WORKER_STARTED = False


def _utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _ensure_worker():
    global _WORKER_STARTED
    with _WORKER_LOCK:
        if _WORKER_STARTED:
            return
        _WORKER_STARTED = True
    threading.Thread(target=_worker_loop, daemon=True).start()


def start_recommendation(prompt, research, fallback=None, allowed_symbols=None):
    """Queue one Hermes recommendation and return its job id."""
    global _PENDING
    text = (prompt or "").strip()
    if not text:
        raise ValueError("Recommendation prompt is required.")
    if len(text) > hermes_bridge.MAX_MESSAGE:
        raise ValueError(f"Recommendation prompt is limited to {hermes_bridge.MAX_MESSAGE} characters.")
    allowed = sorted({str(item).strip().upper() for item in (allowed_symbols or []) if str(item or "").strip()})
    with _LOCK:
        if _PENDING >= MAX_PENDING:
            raise RuntimeError("The recommendation service is busy; try again shortly.")
        job_id = uuid.uuid4().hex
        _JOBS[job_id] = {
            "id": job_id,
            "state": "queued",
            "mode": "recommend",
            "prompt": text,
            "research": research or {},
            "fallback": fallback,
            "allowed_symbols": allowed,
            "recommendation": None,
            "recommendation_error": None,
            "created": time.time(),
            "started": None,
            "finished": None,
            "error": None,
        }
        _PENDING += 1
    _ensure_worker()
    _QUEUE.put(job_id)
    return job_id


def recommendation_status(job_id):
    """Return a snapshot for a recommendation job, or None when unknown."""
    with _LOCK:
        job = _JOBS.get(str(job_id or ""))
        if job is None:
            return None
        snapshot = {
            "id": job["id"],
            "state": job["state"],
            "mode": "recommend",
            "elapsed": round(max(0.0, (job["finished"] or time.time()) - job["created"]), 1),
            "recommendation": job.get("recommendation"),
            "recommendation_error": job.get("recommendation_error"),
            "fallback": job.get("fallback"),
            "model": hermes_bridge.MODEL,
            "reasoning": hermes_bridge.REASONING,
        }
        if job["state"] == "error":
            snapshot["error"] = job.get("error")
    return snapshot


def _worker_loop():
    global _PENDING
    while True:
        job_id = _QUEUE.get()
        with _LOCK:
            job = _JOBS.get(job_id)
        if job is None:
            with _LOCK:
                _PENDING = max(0, _PENDING - 1)
            _QUEUE.task_done()
            continue
        job["state"] = "running"
        job["started"] = time.time()
        try:
            result = run_research(job["prompt"])
            order = parse_recommendation(result.get("reply"), job.get("allowed_symbols") or [])
            if order:
                action = ((job.get("research") or {}).get("decision") or {}).get("action") or "LONG_SPREAD"
                job["recommendation"] = {
                    "state": "ready",
                    "action": action,
                    "recommended_order": order,
                    "rationale": order["rationale"],
                    "risks": order["risks"],
                    "confidence": order["confidence"],
                    "source": "hermes",
                    "paper_only": True,
                    "created_at": _utc_now(),
                }
            else:
                job["recommendation_error"] = "Hermes did not return a valid structured recommendation."
        except Exception as error:
            job["state"] = "error"
            job["error"] = _clean(str(error))[:2000]
        finally:
            job["finished"] = time.time()
            if job["state"] == "running":
                job["state"] = "ready"
            with _LOCK:
                _PENDING = max(0, _PENDING - 1)
            _QUEUE.task_done()
