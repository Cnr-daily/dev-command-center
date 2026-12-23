# Session note — Python environment and repo rules

- Confirmed the project `.venv` is present and installed the pinned-range dependencies from `backend/requirements.txt`; Flask 3.1.3 is available.
- Updated `README.md` to require cross-session API-index synchronization and cleanup of one-off tests after validation.
- Listed the durable contract/regression tests that must remain; none were deleted because they protect ongoing API, safety, UI, and line-limit behavior.
- Updated `agents.md` to match both policies.
