# Alpaca paper assets and 1D candles

Date: 2026-12-21

## Problem

- 1D candle requests for AAPL/SPY returned `blocked: symbol not in plugin allowlist` because `plugins.conf` allowlisted only BTC/USDT and ETH/USDT.
- Even past that gate, stock bars sent `adjust=split`, which Alpaca rejects with HTTP 400, and read the `data` key while the v2 stocks API returns `bars`.
- The asset list returned only the two crypto allowlist entries. The assets endpoint is one ~15 MB page, but `_request_json` capped reads at 200 KB, so parsing failed. The API's `tradable=true` filter is ignored, so filtering had to be client-side.

## Changes

- `alpaca.py`: 32 MB asset read cap via `max_bytes`, HTTP error bodies parsed as JSON.
- `alpaca_broker.py`: removed plugin allowlist/max_symbols gating from asset and order routes; equities/ETFs only (options and crypto excluded); client-side active/tradable filter; `total`, `query`, `truncated`; 60-second asset cache; symbol query.
- `alpaca_candles.py`: removed allowlist gating; removed `adjust`; accepts `bars`/`data`; crypto uses `/v1beta3/crypto/us/bars` with its per-symbol map; IEX fallback on "recent SIP data" 403; windows sized to the requested bar count so the newest bars are returned; explicit empty-window state.
- `handler.py`: passes `query` to `list_assets`.
- Frontend: asset filter input with 300 ms debounce, filtered selects, preserved Y/X selections, status counts, cache-busted import.
- Tests: split paper routes into `test_alpaca_paper_routes.py` + `alpaca_support.py`; added query, cache, crypto endpoint, IEX fallback, empty-window, and no-allowlist coverage.
- Docs: README/api index/frontend README and a comment in `plugins.conf` clarifying that the allowlist governs external plugins only.

## Verified

- Live: 5007 returns 250 of 13,535 equities; query `msf` returns 12 matches including MSFT; 5009 AAPL/SPY 1D returns 83 bars through 2026-12-18; BTC/USDT 1D returns 120 bars through 2026-12-20.
- Browser: search MSFT -> 1 match; select MSFT for Y, clear filter (Y preserved as current), pick AAPL for X, load candles -> READY with 83 aligned candles.
- Tests: 107 passed / 45 subtests; 17 frontend tests; 6 node API-client tests.

## Next step

- Preserve the ticket selection across filter clears (it currently resets to the first page asset); the Y/X selections are preserved.
- Optional: add a manual refresh for the 60-second asset cache if the catalogue must be current immediately.
