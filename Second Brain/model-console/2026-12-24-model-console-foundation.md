# Model console foundation

Date: 2026-12-24

## Changed

- Added `backend/command_center/model_runtime/` with a single-job background worker, an isolated JSONL transcript directory, and handlers for status/start/poll.
- Added routes 6001-6003 for `model_dashboard` and registered them in the route table.
- Added `frontend/model-dashboard.html`, its CSS, API module, and chat hook. The page shows model/reasoning metadata, runtime state, queue depth, recent jobs, and a chat thread.
- Added `scripts/model_chat.py`, a Python trigger that enqueues a job, polls it, and prints the reply or full job JSON.
- Added backend tests (`test_model_dashboard.py`, `test_model_chat_cli.py`) and frontend/API-client coverage.
- Updated `README.md`, `agents.md`, `docs/roadmap.md`, `CHANGELOG.md`, and `pyproject.toml` to 0.2.0.

## Decisions

- The console is model-text only: no tool execution, shell access, file reads, or order placement.
- Browser and Python jobs share one worker and queue; the queue is in memory and lost on restart, matching the existing Hermes worker.
- Transcripts are isolated under `backend/model/chat/` and never reuse trading sessions.
- The model dashboard is a dedicated page, not another panel inside the trading terminal.

## Verified

- `make test`: 125 backend tests, 19 frontend tests, and 8 API-client tests pass.
- Real CLI run through the Flask worker returned `END_TO_END_OK`.
- Browser run returned `UI_OK4`, reached job `ready`, and returned the chat state to idle.

## Next step

- Deploy the Cloudflare Worker and document its model-key secret; the local dashboard remains the background queue.