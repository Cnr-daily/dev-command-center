# Agent and contributor rules

## Hard limits and organization
- Keep every individual file at 300 lines or fewer, including code, tests, configuration, and documentation. Split by responsibility; never minify to evade the limit.
- Keep modules cohesive and organized by feature/layer. Avoid catch-all files and speculative abstractions.
- Do not commit credentials, machine-specific files, or generated/vendor code.

## Frontend-first quality gate
1. Build each feature in the frontend first, including clear loading, empty, disconnected, error, and confirmation states as applicable.
2. Test UI, keyboard access, responsive behavior, content, and truthful demo states.
3. Have the user review the completed frontend feature before implementing its backend counterpart.
4. Shape backend contracts and behavior to the reviewed frontend; do not build backend features ahead of their UI.
5. Use test-driven development for behavior: write a focused failing test, verify it fails, implement the smallest change, then rerun focused and full tests.

## Backend API routing
- Keep Flask hosting, API dispatch, and each feature handler in separate focus-specific packages under `backend/`.
- Dispatch API packets by integer index through a dictionary lookup. Validate the registered source, destination, and payload before calling a handler.
- Treat source/destination as routing assertions, not authentication. Reject unknown indexes and mismatches; never accept arbitrary URLs, shell commands, or network destinations.
- Keep the index map synchronized across sessions: update the route registry, frontend hooks, tests, and `README.md` in the same change; audit all route IDs before closing each session.
- Bind to `127.0.0.1` by default; run with debug and reloader disabled. Keep responses bounded and redact sensitive values.

## Test-file lifecycle
- Remove test files created only for a one-off session once their feature passes; do this during task cleanup, not before verification.
- Preserve durable regression/contract tests listed in `README.md`; do not automatically delete tests that protect ongoing behavior.

## Session notes
- Save a brief summary for each substantial work session in `Second Brain/<focus-area>/<YYYY-MM-DD>-<topic>.md`.
- Record changed areas, decisions, and the next step. Keep notes concise; never save credentials, secrets, or full transcripts.

## Integration and safety boundaries
- Git discovery and analysis are local and read-only by default. Require explicit confirmation before pull, checkout, commit, push, or other mutations.
- Cloudflare starts with read-only analytics. Keep credentials outside source control and browser code; never log or expose tokens.
- Squid management is limited to the user's own local Linux system and an explicit allow-list. Start read-only; require confirmation before config changes or service actions. Filter writes use a root-owned helper outside the writable source tree; access logs are shown only when locally readable, omit query strings, and omit single-address ACLs.
- Cloudflare credentials stay server-side. The Workers view verifies the token, lists Worker names only, and never exposes the token or Authorization header.
- The browser UI must not display API indexes, route destinations, hook names, or backend packet internals. Only the backend owns those routing details.
- Constrain repository access to user-selected roots and redact secrets from UI, logs, and errors.
- The trading page is a three-zone quant research console with stock-pair/candle analysis, pair discovery/stress tests, paper-only Alpaca asset/order routes, and a background Hermes research chat. It uses no live data and no live execution; paper orders submit only to Alpaca's paper account. Broker credentials, if configured, stay in the ignored `trading.conf` and are read only server-side. The read-only MCP surface exposes quant/discovery/stress/DTW/sites/config tools; the chat worker invokes Hermes with the solar-mini-4-5 model, ultra reasoning, and the repo-local `trading-brain/` skills, returning research only. The Notice bot is disabled/dry-run by default; it reads the Hermes decision journal, posts only above-threshold paper decisions to Discord/console, records human approvals, and never places orders. Live Discord needs a bot token/channel/owner ID in the ignored `trading.conf` or `DISCORD_BOT_TOKEN`. `python scripts/check_alpaca.py` verifies the engine's config path and paper-account access without printing the secret; a 401 means Alpaca is rejecting the key pair.

## Frontend and accessibility
- Treat the dashboard as a Monitor surface and the terminal as Command/Inspect: prioritize useful state and hierarchy over decoration.
- Use semantic HTML, keyboard access, visible focus, responsive layouts, and accessible contrast.
- Never present demo or unavailable data as live metrics.
