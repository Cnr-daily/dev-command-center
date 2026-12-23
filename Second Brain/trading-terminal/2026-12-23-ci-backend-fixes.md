# CI backend failures (2026-12-23)

## Changed areas

- `backend/command_center/modules/trading_terminal/hermes_bridge.py`
  - Removed the `shutil.which("hermes")` pre-check in `run_research`; resolution now happens at exec time, so a missing tool still raises `HermesError("Hermes is not available.")` via the existing `FileNotFoundError`/`PermissionError` handler.
  - `_hermes_bin` deleted as dead code.
- `backend/tests/test_server_api.py`
  - `test_server_entrypoint_lives_at_repository_root` now uses `.venv/bin/python` when present, else `sys.executable`.
- `backend/tests/test_chat_memory.py`
  - `test_background_compactor_polls` waits up to 5s for all four log entries before asserting, instead of reading the log the instant the transcript clears.
- `backend/tests/test_trading_research.py`
  - Added `test_run_research_missing_binary_is_reported` to keep coverage of the removed pre-check.

## Decisions

- Root causes were environmental, not logic: CI has no `.venv` and no `hermes` binary, while the test and bridge both assumed them. Two tests patched `subprocess.run` but never got there because the bridge exited early.
- Preferred fixing the assumptions over wiring CI tooling that cannot exist (installing Hermes in CI). The bridge still fails fast and with the same message when the CLI is absent.

## Verification

- `make test`: 116 backend tests OK, 18 frontend tests OK, 6/6 node tests pass.
- `make check`: line limit and secret scans clean.
- CI-style run from a copy with no `.venv` and `PATH` lacking `~/.local/bin`: 116 tests OK.

## Next step

Commit (one logical change) and push to `main`; confirm the `Backend tests` job goes green on the new run.