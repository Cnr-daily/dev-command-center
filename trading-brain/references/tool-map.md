# Tool and Route Map

## MCP tools (read-only)

| Tool | Use | Does not |
| --- | --- | --- |
| `trading.quant` | Analyze one explicit pair | Place orders, fetch live data |
| `trading.discover_pairs` | Rank pairs in a supplied universe | Discover live universes, execute |
| `trading.stress_test` | Run deterministic scenarios | Cost-aware backtest, execute |
| `trading.dtw` | Compare sequence shape | Establish cointegration |
| `trading.sites` | List API service catalog | Connect or authenticate |
| `trading.config` | Show redacted config status | Reveal secrets |
| `trading.alpaca` | Read-only Alpaca account check | Place orders, return credentials |
| `trading.news` | Fetch ForexFactory + CNN headlines and a keyword bias | Predict prices, place orders |
| `trading.decide` | Second-to-last paper decision: quant analysis, skill guards, news, estimates, local journal | Execute, override final authority |

## HTTP routes (frontend dispatch)

| Route | Destination | Use |
| --- | --- | --- |
| 5001 | `trading_terminal` | Status, config, MCP tool list |
| 5002 | `trading_terminal` | Analyze one explicit pair, or run a paper decision with `decision: true` |
| 5003 | `trading_terminal` | Pair discovery for a supplied universe |
| 5004 | `trading_terminal` | Stress test one pair |
| 5005 | `trading_terminal` | Start a background Hermes research job |
| 5006 | `trading_terminal` | Poll a Hermes research job |

All routes require `source: "frontend"` and the matching destination. They are local read-only research paths; none is an order route.

## Decision journal

`trading.decide` appends one redacted JSON line per paper decision to `trading-brain/history/decisions.jsonl`. The record includes the quant metrics, action, autonomy, estimated win/loss, reward-risk, timespan, skill versions, guard state, news source/bias, data hash, and execution/authority fields. It does not include credentials, full price arrays, or process transcripts. The folder is separate from `skills/`; the skills remain the guard database. The journal is gitignored and is local research history, not an execution log.

## Background worker

The chat worker runs one Hermes CLI process per job with `upstage/solar-mini-4-5:free`, `--reasoning ultra`, and the trading-brain skills. It processes jobs sequentially in a daemon thread and exposes only the final reply. It is not a market-data feed and does not connect to a broker.