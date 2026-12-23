# Hermes paper recommendation worker and candle reorder

Date: 2026-12-21

## Changed

- Backend: `recommendation_parsing.py` (untrusted JSON extraction + strict order validation), `hermes_recommendation.py` (separate queue, deterministic fallback), `recommendation.py` (research + prompt + job), `api_index.py` routes 5010/5011, and `handler.py` wrappers.
- Frontend: `order-recommendation.mjs` (job polling, proposal rendering, apply-to-ticket), `asset-list.mjs` (cached list/filter/BTC-ETH desk pairs), `paper-ticket.mjs` integration, `trading-console.mjs` bindings, `trading-terminal.html` recommendation card and candle panel moved above the desk bar, `quant-recommendation.css`, and cache-busted script/CSS versions.
- Tests: `backend/tests/test_recommendation.py` (parsing plus 5010/5011 with stubbed research/Hermes), api-client route-map and frontend contract updates, README/frontend README route and hook docs.

## Verified

- Real Hermes job with the seed-7 cointegrated pair: 5010 queued, job completed with source `hermes`, action `LONG_SPREAD`, AAPL buy 1 market day. Apply filled the ticket (AAPL, qty 1, market) and enabled Place paper order. The paper order was not submitted.
- Default BTC/USDT vs ETH/USDT: `NO_TRADE`, source "Deterministic research · no trade", status "Research recommends no trade; no paper order to apply.", apply disabled; the ticket remains valid.
- Candle panel top 715, desk bar top 1061, ticket panel top 2489 (candles above the desk/ordering stack); 253 asset options; 5009 returns 120 BTC/ETH bars and 83 AAPL bars; the old "endpoint not found" no longer reproduces (the stale 5057 process was replaced; backend probes pass).
- 115 passed / 51 subtests; frontend 18 OK; node api-client 6 pass; compile OK.

## Next step

Restart or refresh the app so the running process picks up 5010/5011 and the patched UI; the local 5057 dev server was restarted with the new routes. Use a cointegrated desk pair for an order proposal; the operator reviews the proposal and submits the paper order. The default BTC/ETH pair researches NO_TRADE.