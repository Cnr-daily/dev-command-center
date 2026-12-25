---
name: trading-risk-audit
description: "Pre-trade risk checklist for data quality, liquidity, concentration, limits, news blackouts, and human approval. No execution authority."
version: 1.0.0
author: Dev Command Center
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [trading, risk, audit, compliance, kill-switch]
---

# Risk Audit

Use this skill before any research output is treated as a candidate for human review or an operational workflow. This skill has no execution authority. It cannot place orders or change positions. It gates paper-only autonomous decisions by requiring explicit data, guardrails, and an estimate that is not a guarantee.

## Guardrails

- no_execution
- no_secrets
- explicit_data
- estimate_not_guarantee
- human_approval

## Audit checklist

1. Intent: research, paper, simulation, or execution-adjacent? If execution-adjacent, stop and escalate; this brain does not execute.
2. Data: source, timestamp UTC, staleness, gaps, outliers, corporate actions, currency, and timezone. Reject or flag stale/ambiguous data.
3. Instrument: symbol/renault, contract specs, tick size, lot size, trading hours, holidays, and settlement.
4. Liquidity/spread: quoted spread, depth, typical volume, and market impact. Do not assume liquidity from price alone.
5. Risk: volatility, drawdown, correlation with existing exposure, concentration, and leverage/margin.
6. Signal: ADF/Hurst/z-score/hedge stability, out-of-sample performance, multiple-comparison risk, and cost sensitivity.
7. News/events: earnings, central bank, regulatory, geopolitical, or currency events that could create a blackout or gap.
8. Limits: position, notional, loss, velocity, and counterparty limits. State what is not known.
9. Approval: who is the human owner, what is the explicit approval, and what is the kill switch/exit condition?
10. Logging: record the audit inputs, decision, reviewer, and timestamp without secrets.

## Output

- `pass`, `pass_with_conditions`, `blocked`, or `insufficient_data`.
- The specific checks that passed or failed, with evidence.
- Conditions or limits required for human review.
- The kill switch/exit condition and the next check.
- An explicit statement that no order was placed and execution requires a separate approved path.

Do not use this audit to bypass a control, relax a limit, or justify automatic execution. If any required input is missing, return `insufficient_data` rather than guessing.