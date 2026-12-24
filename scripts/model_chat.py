#!/usr/bin/env python3
"""Trigger a model console job from a Python process.

The dashboard must be running. The script enqueues one job, polls it, and
prints the final reply. It never exposes prompts, transcripts, or credentials.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = "http://127.0.0.1:5000"
DESTINATION = "model_dashboard"
START_INDEX = 6002
POLL_INDEX = 6003
DEFAULT_TIMEOUT = 180.0


def _post(base_url: str, index: int, payload: dict, timeout: float = 10.0) -> dict:
    packet = {
        "index": index,
        "source": "frontend",
        "destination": DESTINATION,
        "payload": payload,
    }
    request = Request(
        f"{base_url.rstrip('/')}/api/dispatch",
        data=json.dumps(packet).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {error.code}: {detail}") from error
    except URLError as error:
        raise RuntimeError(
            f"Cannot reach {base_url}. Start the dashboard with "
            ".venv/bin/python server.py first."
        ) from error
    if body.get("status") != "ok":
        message = (body.get("error") or {}).get("message", "API request failed.")
        raise RuntimeError(message)
    return body["data"]


def trigger(
    base_url: str,
    message: str,
    session_id: str | None = None,
    context: str = "",
    timeout: float = DEFAULT_TIMEOUT,
) -> dict:
    text = (message or "").strip()
    if not text:
        raise ValueError("Message is required.")
    session = (session_id or "").strip() or uuid.uuid4().hex
    started = _post(
        base_url,
        START_INDEX,
        {"message": text, "session_id": session, "context": context},
    )
    if started.get("state") != "queued":
        raise RuntimeError(started.get("message") or "The model job was not queued.")
    job_id = started.get("job_id")
    if not job_id:
        raise RuntimeError("The model job did not return an id.")

    deadline = time.monotonic() + timeout
    delay = 0.5
    while time.monotonic() < deadline:
        time.sleep(delay)
        delay = min(2.0, delay * 1.5)
        job = _post(base_url, POLL_INDEX, {"job_id": job_id})
        if job.get("state") == "ready":
            return job
        if job.get("state") == "error":
            raise RuntimeError(job.get("error") or "The model job failed.")
    raise TimeoutError("The model job did not finish before the timeout.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Enqueue and wait for a model console job.",
    )
    parser.add_argument("--message", required=True, help="Prompt to send to the model.")
    parser.add_argument("--session", help="Optional session ID (default: a new UUID).")
    parser.add_argument("--context", default="", help="Optional bounded context to include.")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Dashboard base URL (default: {DEFAULT_BASE_URL}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="Maximum seconds to wait for the reply (default: 180).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full job object instead of only the reply.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        job = trigger(
            args.base_url,
            args.message,
            args.session,
            args.context,
            args.timeout,
        )
    except (ValueError, RuntimeError, TimeoutError) as error:
        print(f"model_chat: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(job, ensure_ascii=False, indent=2))
    else:
        print(job.get("reply", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())