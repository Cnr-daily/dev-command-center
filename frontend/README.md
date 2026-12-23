# Frontend

A modular HTML/CSS frontend for a local-first developer command center, with small same-origin API hooks.

## Pages

- `index.html` — overview and recommended first-run sequence.
- `repositories.html` — selected roots, public GitHub metadata lookup, and structure-analysis preview.
- `workers.html` — Cloudflare OAuth sign-in, inventory, and read-only analytics view.
- `squid.html` — live local Squid status, access-log state, one gated service action, and outbound filter preview.
- `trading-terminal.html` — three-zone quant research console: desk input, stock-pair/candle controls, spread/overlay charts, cointegrated pairs matrix, paper ticket with a filterable Alpaca orderable-stock list and paper-only order submission, a Hermes recommended-order panel that fills the ticket (proposal only; the operator submits through the paper order control), the candle panel at the top of the working column, Hermes R&D chat, macro calendar placeholder, and derived split-liquidity/OBI. No live data or live execution; paper orders submit only to Alpaca's paper account.

## Structure

- `assets/css/` — shared tokens, shell, feature layouts, and responsive rules.
- `assets/js/api/dispatch.mjs` — constructs indexed packets and posts to the local API.
- `assets/js/hooks/squid.mjs` — loads Squid status and wires the gated action selector, filter preview, and log/connections rendering.
- `assets/js/hooks/workers.mjs` — loads the OAuth-aware Cloudflare status and worker inventory.
- `assets/js/hooks/repositories.mjs` — wires the public GitHub repository lookup.
- `assets/js/hooks/trading-console.mjs` — boots the console, status/feed/UTC/session indicators, tabs, search, and account selector.
- `assets/js/hooks/desk-console.mjs` / `desk-view.mjs` — pasted-data and stock-pair analysis, matrix rendering, row loading, stress audit, ticket/depth updates, candlestick rendering.
- `assets/js/hooks/paper-ticket.mjs` — Alpaca orderable-stock list, stock-pair candle loading, and paper-only order validation/submission; it delegates the filtered list to `asset-list.mjs` and the recommendation panel/apply to `order-recommendation.mjs`.
- `assets/js/hooks/asset-list.mjs` — cached Alpaca equity/ETF list, symbol filter, and the BTC/ETH desk pairs.
- `assets/js/hooks/order-recommendation.mjs` — Hermes recommendation job polling, proposal rendering, and apply-to-ticket.
- `assets/css/quant-recommendation.css` — recommended-order panel styles.
- `assets/js/hooks/research-console.mjs` — pair discovery and stress-test workspace.
- `assets/js/hooks/hermes-chat.mjs` — background Hermes job submission and polling.
- `assets/js/charts/quant-charts.mjs` — dependency-free canvas spread/overlay painters.
- `../trading-brain/` — repo-local research/risk skills and references; sync with `../scripts/install-trading-brain.sh`.
- `tests/` — Python route/page contracts and Node API-client tests.

Run the site through the Flask host so same-origin API hooks work. See `../backend/README.md`. Run tests from the project root:

```sh
python3 -m unittest discover -s frontend/tests -v
node --test frontend/tests/api-client.test.mjs
```

Keep every file within the 300-line limit in `../agents.md`. Review each frontend feature before building its real backend integration.
