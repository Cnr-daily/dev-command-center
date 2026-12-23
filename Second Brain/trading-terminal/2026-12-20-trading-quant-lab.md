# Session note — trading quant lab, provider index, and MCP foundation

- Replaced the trading preview with a simulated quant lab. It uses a deterministic sample or pasted Y/X series, computes OLS hedge ratio, ADF p-value, Hurst, rolling z-score, Kalman hedge, and a paper signal. It blocks trades when ADF >= 0.05 or Hurst >= 0.5.
- Added route 5001 for quant-lab status, the 12-provider API research index, redacted `trading.conf` status, MCP tool/command status, and a sample pair. Added route 5002 for paired-series analysis.
- Added `trading.conf.example` and ignored `trading.conf`; the loader returns booleans and broker name only, never secret values.
- Added a stdio MCP server with `trading.quant`, `trading.sample`, `trading.sites`, `trading.config`, and `trading.dtw`. It is read-only and newline-delimited JSON-RPC.
- Added a canvas for spread history and a vector arrow for long/short paper decisions. The UI is simulated and has no live feed, broker connection, or order execution.
- Added a provider index based on current public comparisons: Alpaca, IBKR, Tradier, OANDA, Saxo, TradeStation, Binance, Bybit, OKX, Kraken, Coinbase Advanced, and Deribit. Notes are research-only, not recommendations.
- Verified: 56 backend tests, 11 frontend tests, MCP initialize/tools-list, browser quant-lab run with 12 provider rows, and no horizontal overflow.
- Next: connect a broker/exchange read-only market-data adapter when the user supplies credentials; keep execution behind a separate safety review.
