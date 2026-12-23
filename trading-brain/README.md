# Trading Brain

This folder is the research and risk brain for the AI agent that performs trades in Dev Command Center. It is repository-local so it can be improved, versioned, and reviewed like code. It is not a general-purpose assistant prompt and it does not grant trading authority.

## Scope

Use these skills only for the trading agent's research and pre-trade work: stock news, international market price monitoring, pair discovery, stress testing, risk audit, and second-to-last paper decisions. Do not use them for unrelated tasks. The brain is advisory and research-only. It never places orders, connects to a broker, or turns a signal into automatic execution. Any live action requires a separate, explicitly approved operational path and a human owner.

The model is one input, not an oracle. It has influence on analysis quality, not on outcome guarantees. Treat every recommendation as a hypothesis with evidence, assumptions, risk, and a next check.

## Folder map

- `SKILL.md` is the main brain entry: scope, operating loop, tool map, output contract, and escalation rules.
- `skills/trading-trade-brain/` mirrors the main entry for Hermes skill installation.
- `skills/trading-market-research/` covers stock news and international market research.
- `skills/trading-price-monitor/` covers price-change monitoring, UTC alignment, staleness, and alerts.
- `skills/trading-pair-discovery/` covers cointegration, hedge ratios, ADF, Hurst, z-score, and pair selection.
- `skills/trading-backtest-stress/` covers deterministic stress scenarios and backtest limits.
- `skills/trading-risk-audit/` covers pre-trade checks, limits, human approval, and the kill switch.
- `references/output-contract.md` defines the research response shape.
- `references/data-schemas.md` defines the payloads used by the app and MCP tools.
- `references/tool-map.md` maps MCP tools and HTTP routes to research jobs.
- `history/decisions.jsonl` is generated paper-decision history (gitignored); `history/README.md` defines the redacted record schema.

## Install or sync

The repository folder is the source of truth. To load the skills into the current Hermes profile:

```bash
./scripts/install-trading-brain.sh
```

The script copies each `skills/*/SKILL.md` into `${HERMES_HOME:-$HOME/.hermes}/skills/<skill-name>/SKILL.md`. Rerun it after editing this folder. The Flask chat worker also names these skills explicitly, so a stale install can make chat fail with an unknown-skill error.

Do not copy credentials, API keys, or broker secrets into this folder or into skill text. `trading.conf` stays ignored and is read server-side only.

## How the pieces fit

1. The user or the trading agent supplies a scoped research request and, when needed, explicit price arrays.
2. The app or Hermes agent uses the read-only MCP tools: `trading.quant`, `trading.discover_pairs`, `trading.stress_test`, `trading.dtw`, `trading.sites`, `trading.config`, `trading.alpaca`, `trading.news`, and `trading.decide`.
3. `trading.decide` runs the quant analysis, reads the repo-local skills as the guard database, fetches ForexFactory/CNN headlines for a conservative bias, estimates win/loss and reward-risk, and appends a redacted local journal record. It remains second-to-last; a human or approved execution layer is final.
4. The background chat worker invokes Hermes with the solar-mini-4-5 model, ultra reasoning, and these skills. It returns a final research reply, not a trade ticket or order.
5. The risk audit gate decides whether a result is suitable for a human review. It never authorizes execution.
6. Every output states data provenance, timestamps, assumptions, confidence, and the next check.

## Safety boundaries

- No live market data unless a named, authenticated source is configured. The default lab is offline or paper/simulated.
- No broker connection, order placement, position change, or account mutation from this brain.
- No secret values in prompts, logs, chat replies, or skill text.
- No fabricated live metrics. Label simulation, paper, derived, and live data distinctly.
- News headlines are a fixed-source keyword heuristic, not a price forecast.
- No automatic execution, no high-frequency trading, and no guarantee of profit or outcome.
- The decision journal is local research history, not a transcript or execution log.
- If data is missing, stale, ambiguous, or the request would cross into execution, stop and ask for a named source or explicit human approval.