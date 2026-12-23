# Research Output Contract

Use this shape for a research note. Keep it compact; omit fields only when genuinely unavailable, and say "unavailable" rather than inventing a value.

```text
claim: <one falsifiable sentence>
evidence:
  - <source> | <event/publication time UTC> | <what it supports>
data_status: live | paper | simulated | derived | unavailable
window: <start> to <end> UTC | <sampling interval>
assumptions:
  - <alignment/currency/timezone/corporate-action/sampling assumption>
method: <quant method, tool, and parameters>
result:
  - pair/asset, hedge ratio, ADF p, Hurst, z-score, action, sample size
  - stress scenarios and what changed
risk:
  - <main failure mode>: <evidence or unknown>
confidence: low | medium | high
  - <why>
next_check: <specific data/event/observation>
execution: none
```

Rules:

- `execution: none` is the default for this brain. Do not add order instructions.
- If data is stale, missing, or ambiguous, set `data_status: unavailable` or `derived` and explain why.
- Distinguish fact, inference, and speculation. Do not present a headline as a price forecast.
- State multiple-comparison and out-of-sample limits for pair discovery.
- State that stress results are deterministic and not a cost-aware backtest.
- Do not include credentials, API keys, or full process transcripts.