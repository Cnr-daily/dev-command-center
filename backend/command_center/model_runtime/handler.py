"""HTTP handlers for the standalone model console."""

from __future__ import annotations

from . import bridge
from .config import MAX_CONTEXT, MAX_MESSAGE, MAX_PENDING, MODEL, REASONING


def status(_payload: dict) -> dict:
    available = bridge.hermes_available()
    return {
        "module": "model_dashboard",
        "state": "ready" if available else "unavailable",
        "state_label": "Model console ready" if available else "Model runtime unavailable",
        "model": MODEL,
        "reasoning": REASONING,
        "worker": bridge.worker_state(),
        "pending": bridge.pending_count(),
        "recent_jobs": bridge.jobs(),
        "limits": {
            "message": MAX_MESSAGE,
            "context": MAX_CONTEXT,
            "pending": MAX_PENDING,
        },
        "chat_dir": str(bridge.CHAT_DIR),
    }


def start(payload: dict) -> dict:
    try:
        job_id = bridge.start_job(
            payload.get("message", ""),
            payload.get("session_id"),
            payload.get("context", ""),
        )
    except ValueError as error:
        return {
            "module": "model_dashboard",
            "state": "invalid_request",
            "state_label": "Invalid input",
            "message": str(error),
        }
    except bridge.BusyError as error:
        return {
            "module": "model_dashboard",
            "state": "busy",
            "state_label": "Runtime busy",
            "message": str(error),
        }
    return {
        "module": "model_dashboard",
        "state": "queued",
        "state_label": "Job queued",
        "job_id": job_id,
    }


def poll(payload: dict) -> dict:
    job = bridge.status(str(payload.get("job_id", "")))
    if job is None:
        return {
            "module": "model_dashboard",
            "state": "invalid_request",
            "state_label": "Invalid input",
            "message": "Unknown model job.",
        }
    return {"module": "model_dashboard", **job}