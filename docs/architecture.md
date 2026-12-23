# Architecture outline

## Product shape

A local-first developer dashboard for selected repositories and developer infrastructure. The UI makes state visible before offering actions.

## Layers

1. **Frontend** — modular HTML/CSS pages and small API hooks. Each feature is tested and reviewed before its backend counterpart.
2. **Flask host** — repository-root `server.py` starts on `127.0.0.1` and moves to another free loopback port if needed; the app serves `frontend/` and exposes the local API.
3. **API engine** — parses a bounded JSON packet, performs direct integer-index lookup, then uses a separate route guard to verify the registered source/destination before invoking only the mapped handler.
4. **Feature modules** — separate packages for overview, repositories, Cloudflare Workers, Squid, and trading preview.
5. **Adapters** — Git remains a preview; public GitHub metadata lookup and official Cloudflare OAuth read-only status are implemented behind indexed routes; local Squid status/log inspection is implemented behind confirmation-gated control/filter routes.

## Packet and route contract

```json
{"index": 2001, "source": "frontend", "destination": "repositories", "payload": {}}
```

`index` is the lookup key; source and destination must match its registered route. The caller cannot choose a URL, Python function, or shell command. Source/destination fields verify routing intent but do not authenticate the caller. The server stays on loopback.

| Index | Source | Destination | Handler scope |
|---:|---|---|---|
| 1001 | frontend | overview | Readiness summary |
| 2001 | frontend | repositories | Disconnected read-only summary |
| 2002 | frontend | github | Public GitHub repository metadata lookup |
| 3001 | frontend | cloudflare_workers | Read-only OAuth/account/Worker inventory when authorized |
| 4001 | frontend | squid_proxy | Local service, config, endpoint, source networks, and log status |
| 4002 | frontend | squid_proxy | Preview normalized outbound domain filter |
| 4003 | frontend | squid_proxy | Apply filter with exact consent and root-owned helper |
| 4004 | frontend | squid_proxy | Start/stop/pause/resume Squid with exact consent |
| 5001 | frontend | trading_terminal | Quant-console status, redacted config, MCP tool list, and service readiness |
| 5002 | frontend | trading_terminal | Paired-series quant analysis and paper signal |
| 5003 | frontend | trading_terminal | Rank pairs in a supplied universe by cointegration evidence |
| 5004 | frontend | trading_terminal | Deterministic stress scenarios for one pair |
| 5005 | frontend | trading_terminal | Enqueue a background Hermes research job |
| 5006 | frontend | trading_terminal | Poll a background Hermes research job |

Success and error responses use a consistent JSON envelope. Unknown indexes and source/destination mismatches are rejected before a handler runs.

## Module tree

- `backend/command_center/web_host/` — frontend serving routes.
- `backend/command_center/api_engine/` — packet parsing, index registry, dispatch, and safe errors.
- `backend/command_center/modules/<focus>/` — one handler package per frontend feature; Squid also has `inspection.py` and `access_log.py` for bounded local parsing.
- `backend/tests/` — API, routing, and safety-contract tests.
- `frontend/assets/js/api/` and `frontend/assets/js/hooks/` — shared packet client and per-page hooks.

## Data and safety boundaries

- Repository scans are limited to user-selected local roots and read-only status/structure inspection.
- Cloudflare uses official read-only analytics through OAuth; client credentials and tokens stay server-side and are redacted. No token is returned to the browser.
- Squid begins with local status and sanitized configuration; any write or service action requires explicit confirmation. Access-log entries omit query strings and single-address ACLs are not displayed.
- The trading module is a simulated quant lab. It uses user-pasted series only, with no demo data, reports OLS/ADF/Hurst/z-score/Kalman outputs, and never enables execution. Broker credentials stay in the ignored `trading.conf` and are read only server-side; the MCP surface is read-only.
- The trading module does not provide live market data, broker connections, or order execution.
- Do not allow the API engine to become a general-purpose proxy or shell executor.
- Keep all files at 300 lines or fewer.
