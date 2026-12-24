# Dev Command Center

## Request summary

The requested deliverable is a local Flask server that hosts the existing frontend at a browser-accessible localhost URL. Its backend must remain separate from the frontend and be organized into focused modules. An indexed API engine should route each packet to the right module using a direct integer-index lookup, then validate the packet's declared source and destination before dispatch. The frontend should have a polished, distinctive visual system and provide useful, honest views for repository work, Cloudflare Workers, local Squid management, and a future trading terminal. Frontend features must be reviewed before their backend counterparts, and every project file must stay at or below 300 lines.

## Current project location

`/home/stark/Desktop/dev-command-center` is the existing project on the GUI Desktop. The alternate path `/home/stark/desktop/dev-command-centre` was not present, so work stays in the existing project to avoid splitting files between two roots.

## Run locally

Create an isolated environment and install the backend dependency:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python server.py
```

Open the URL printed by `server.py`. The server starts on `127.0.0.1:5000` and automatically moves to the next free loopback port if that port is already in use.

The Squid filter helper is not installed by default. To enable confirmed filter writes, install the root-owned helper once with:

```sh
sudo ./scripts/install-squid-helper.sh
```

Then reload the Squid page. Service start/stop/pause/resume still require the local polkit authorization prompt and an exact confirmation phrase.

Live access-log entries also require the API process to be able to read `/var/log/squid/access.log`. If it is unreadable, the Squid page shows an unavailable state rather than fabricated entries.

For Cloudflare Workers, create an OAuth client in Cloudflare with the authorization-code flow and the scope `workers-platform.read`. Use this local redirect URI:

```text
http://127.0.0.1:8765/oauth/cloudflare/callback
```

Then set these environment variables before starting the server:

```sh
export CLOUDFLARE_OAUTH_CLIENT_ID='your-client-id'
export CLOUDFLARE_OAUTH_CLIENT_SECRET='your-client-secret'
export CLOUDFLARE_ACCOUNT_ID='your-account-id'
```

Never commit those values. Start the server, open Workers, and choose **Sign in with Cloudflare**. The authorization code is exchanged server-side, and the access token is stored outside the repository with mode `0600` under `~/.config/dev-command-center/cloudflare-oauth.json`. The browser never receives the token. If the callback port is already in use, stop the other process before starting Command Center; the OAuth callback must stay on loopback.

For GitHub, public repository metadata needs no credentials. Set `GITHUB_TOKEN` server-side only if you also need private repositories; the token is never sent to the browser.

For the trading quant lab, copy `trading.conf.example` to `trading.conf`, fill in one broker's key ID and secret, and set `paper = true` while testing. `trading.conf` is ignored by git and is read only server-side. The lab never sends credentials to the browser and does not place orders. To expose the read-only MCP tools:

```sh
.venv/bin/python -m backend.command_center.modules.trading_terminal.mcp
```

The MCP server uses newline-delimited JSON-RPC over stdio and exposes `trading.quant`, `trading.sites`, `trading.config`, and `trading.dtw`. It is registered with Hermes as `dev-command-center-trading` (stdio, four read-only tools), and those tools are callable directly. The example config also lists every API service the bot can use in `[services]`; the server reads only the active `[broker]`, and the remaining entries need a read-only adapter before use.

## Indexed API packet

The browser posts to `POST /api/dispatch` with this envelope:

```json
{"index": 2001, "source": "frontend", "destination": "repositories", "payload": {}}
```

The API engine uses the integer `index` as a direct dictionary key, then a separate route guard checks the registered source and destination before a handler runs. The source and destination are routing assertions, not user authentication. Unknown indexes and mismatched routes are rejected. The engine does not accept arbitrary URLs, shell commands, or network destinations.

| Index | Destination | Purpose |
|---:|---|---|
| 1001 | `overview` | Local API and integration readiness |
| 2001 | `repositories` | Read-only repository summary hook |
| 2002 | `github` | Read-only public GitHub repository metadata lookup |
| 3001 | `cloudflare_workers` | Read-only OAuth/account/Worker inventory when authorized |
| 4001 | `squid_proxy` | Local Squid service, config, endpoint, source networks, and access-log status |
| 4002 | `squid_proxy` | Preview a normalized outbound destination-domain filter |
| 4003 | `squid_proxy` | Apply the filter with exact operator consent and root-owned helper |
| 4004 | `squid_proxy` | Start/stop/pause/resume Squid with exact operator consent |
| 5001 | `trading_terminal` | Quant-console status, redacted config, MCP tool list, and service readiness |
| 5002 | `trading_terminal` | Analyze paired prices with OLS/ADF/Hurst/z-score/Kalman and a paper signal |
| 5003 | `trading_terminal` | Rank pairs in a supplied universe by cointegration evidence |
| 5004 | `trading_terminal` | Run deterministic level/scale/lag/noise stress scenarios on one pair |
| 5005 | `trading_terminal` | Enqueue a background Hermes research job (solar-mini-4-5, ultra reasoning) |
| 5006 | `trading_terminal` | Poll a background Hermes research job |
| 5007 | `trading_terminal` | List Alpaca paper-account orderable US equities/ETFs (optional symbol filter) |
| 5008 | `trading_terminal` | Submit one validated paper-only order to Alpaca |
| 5009 | `trading_terminal` | Fetch Alpaca stock or crypto candlesticks (bars) for a symbol/timeframe |
| 5010 | `trading_terminal` | Queue a Hermes paper order recommendation for the current desk pair and ticket |
| 5011 | `trading_terminal` | Poll a Hermes paper order recommendation job |
| 6001 | `model_dashboard` | Model, reasoning, runtime state, queue depth, and recent jobs |
| 6002 | `model_dashboard` | Enqueue a standalone model console job |
| 6003 | `model_dashboard` | Poll a standalone model console job |

### Terminal API/hook index

| Operation | Index | Frontend hook(s) | Purpose |
|---|---:|---|---|
| `status` | 5001 | `trading-console` | Quant-lab status, redacted config, broker choices, MCP tool list, and readiness |
| `analyze` | 5002 | `desk-console` | Analyze paired prices with OLS/ADF/Hurst/z-score/Kalman and a paper decision when requested |
| `discover` | 5003 | `research-console` | Rank pairs in a supplied universe by cointegration evidence |
| `stress` | 5004 | `desk-console`, `research-console` | Run deterministic level/scale/lag/noise stress scenarios on one pair |
| `chat_start` | 5005 | `hermes-chat` | Enqueue a background Hermes research job |
| `chat_status` | 5006 | `hermes-chat` | Poll a background Hermes research job |
| `alpaca_assets` | 5007 | `desk-console` | List Alpaca paper-account orderable US equities/ETFs |
| `place_order` | 5008 | `desk-console` | Submit one validated paper-only order to Alpaca |
| `alpaca_candles` | 5009 | `desk-console` | Fetch Alpaca stock or crypto candlesticks (bars) for a symbol/timeframe |
| `hermes_recommend` | 5010 | `order-recommendation` | Queue a Hermes paper order recommendation for the current desk pair and ticket |
| `hermes_recommend_status` | 5011 | `order-recommendation` | Poll a Hermes paper order recommendation job |

### Model API/hook index

| Operation | Index | Frontend hook | Purpose |
|---|---:|---|---|
| `status` | 6001 | `model-dashboard` | Model/reasoning metadata, runtime state, queue depth, and recent jobs |
| `start` | 6002 | `model-dashboard` | Enqueue a standalone model console job |
| `poll` | 6003 | `model-dashboard` | Poll a standalone model console job |

These are initial internal route IDs. Keep this map synchronized across sessions: whenever a route, frontend hook, or module changes, update the route registry, frontend hook, tests, and this README in the same change. Before closing a session, cross-check every frontend index against the registry and documentation. The overview, repository, Cloudflare, and unconfigured paths remain preview/disconnected states; Squid reads local status/log data, Cloudflare reads only with OAuth authorization, and the trading page is a three-zone quant research console with Alpaca stock-candle analysis, pair discovery/stress, and a background Hermes chat worker. Live execution stays disabled; paper orders submit only to Alpaca's paper account.

The model console is a separate model-text surface on the same loopback host. Routes 6001-6003 expose its metadata, enqueue a job, and poll that job; the worker runs one Hermes CLI process at a time and returns only the final reply. It keeps its own JSONL transcripts under `backend/model/chat/` and never reads or writes trading sessions. The page and `scripts/model_chat.py` share the same queue, so a browser job and a Python-triggered job are processed sequentially by one worker.

The repo-local trading brain lives in `trading-brain/`; `scripts/install-trading-brain.sh` syncs its skills into the Hermes profile. Routes 5003-5006 add read-only discovery/stress research and the chat job queue; routes 5007-5011 add paper-only Alpaca asset listing (with a symbol filter), paper order submission, stock/crypto candle fetching, and Hermes paper order recommendations (5010-5011). The recommendation is a proposal only: the frontend applies it to the paper ticket and the operator submits it through 5008; nothing is executed by the worker. The plugin allowlist and max_symbols in `backend/trading/plugins.conf` govern external plugins only; the paper asset, order, candle, and recommendation routes use the broker credentials directly and list active, tradable equities/ETFs (options and crypto are excluded). The worker runs one Hermes CLI process per job, returns only the final reply, and does not expose a shell, prompts, transcripts, or secrets.

The Notice bot (`backend/command_center/modules/trading_terminal/notice_bot.py`, with `notice_core.py`, `notice_platforms.py`, and `notice_service.py`) reads the Hermes decision journal, posts only paper trades above the configured win-rate/reward-risk thresholds to Discord or the console, and records human APPROVE/REJECT responses. It is disabled and dry-run by default, never places orders, and needs a Discord bot token, channel ID, and owner ID in `trading.conf` or `DISCORD_BOT_TOKEN` for live notices. Test with `python scripts/notice_bot.py --status` and `--once --dry-run`; enable with `enabled = true`, `dry_run = false`, and `platform = discord`. Instagram/Mastodon adapters can be added in `notice_platforms.py` behind the same `PlatformAdapter` interface.

The Alpaca API engine reads `backend/trading/trading.conf` or `$TRADING_CONFIG`; run `python scripts/check_alpaca.py` to print the config path, redacted key ID prefix/length, secret length, and the paper-account HTTP result without exposing the secret. A 401 means Alpaca is rejecting the key pair, not that the engine cannot read the file. The asset list caches the full equity/ETF catalogue for 60 seconds server-side so the desk's symbol filter searches without re-fetching the 15 MB response; candles fall back from recent SIP data to the IEX feed when the account is not licensed for the latest SIP bars.

## Model console

Open `model-dashboard.html` after starting the dashboard (`make run` or `.venv/bin/python server.py`) and use the printed URL; if port 5000 is busy, the server prints the next free loopback port. The page shows model/reasoning metadata, runtime state, queue depth, recent jobs, and a chat thread. Jobs run one at a time and return only the final reply.

The same queue can be triggered by a Python process:

```sh
.venv/bin/python scripts/model_chat.py --message "Explain ultra reasoning"
.venv/bin/python scripts/model_chat.py --message "..." --session my-session --json
```

The script waits for the job, prints the reply (or the full job object with `--json`), and exits nonzero on a model error or timeout. Set `MODEL_DASHBOARD_MODEL`, `MODEL_DASHBOARD_REASONING`, `MODEL_DASHBOARD_TIMEOUT`, `MODEL_CHAT_DIR`, or `HERMES_BIN` to override the defaults. The console writes only model text and does not execute commands, place orders, or read local files.

## Development

From the project root:

```sh
make setup   # create .venv and install backend/requirements.txt
make test    # backend suite, frontend suite, and API-client tests
make check   # first-party 300-line limit and tracked-credential scan
make run     # start the Flask host on a free loopback port
```

The canonical test runner is standard-library `unittest`; `pyproject.toml` holds project metadata and Ruff tool configuration only, and runtime dependencies live in `backend/requirements.txt`.

## Automatic test-file cleanup

At the end of a task, automatically remove one-off test files created only for that task after they have passed and served their purpose. Retain the durable regression/contract suite (`backend/tests/test_server_api.py`, `backend/tests/test_model_dashboard.py`, `backend/tests/test_model_chat_cli.py`, `frontend/tests/test_frontend_contract.py`, `frontend/tests/test_frontend_routes.py`, and `frontend/tests/api-client.test.mjs`) because those tests protect ongoing routing, safety, and UI contracts; do not delete them automatically after a run.

## Project map

- `agents.md` — implementation gates, safety boundaries, session notes, and file-size limit.
- `frontend/` — reviewable pages and frontend API hooks.
- `backend/` — Flask host, indexed API engine, and per-feature modules.
- `backend/command_center/model_runtime/` — generic model worker, transcript bridge, and dashboard handlers.
- `frontend/model-dashboard.html` — standalone model console page.
- `docs/` — architecture, security boundaries, and staged roadmap.
- `Second Brain/` — brief session notes by general focus area.

## Safety and development order

Start integrations in a disconnected/read-only state. Cloudflare credentials stay server-side; Squid operations are restricted to the user's local system and need explicit confirmation before changes; the trading page remains a paper trading console with orderable-stock lists, paper-only orders, and stock candles, while live execution stays disabled. The model console is model-text only: it returns replies from the configured model and never executes commands, places orders, or reads local files. The Notice bot is disabled/dry-run by default, posts only above-threshold Hermes paper decisions to Discord/console, records human approvals, and never places orders; live Discord requires a bot token, channel, and owner ID configured server-side. Complete and review each frontend feature before implementing its backend behavior. Run the backend and frontend test instructions in their respective README files. Do not commit tokens, proxy credentials, or private repository data.

## Edge worker

The `worker/` directory deploys the same frontend as a Cloudflare Worker. It serves
the static files, streams model replies through a Durable Object session, and powers
the Cloud AI panel in the trade terminal. See `worker/README.md` for routes, bindings,
and limits. The local Flask server remains available for the quantitative research
and paper-order flows that need the local runtime.

## Design system

The pages share a token set in `frontend/assets/css/tokens.css` with light and dark
themes plus a night terminal palette. Components live in `base.css`, `shell.css`, and
`modules.css`, with page-specific rules in `dashboard.css`, `model-dashboard.css`,
`terminal.css`, and `terminal-ai.css`. Motion and responsive rules are isolated in
`motion.css` and `responsive.css`.
