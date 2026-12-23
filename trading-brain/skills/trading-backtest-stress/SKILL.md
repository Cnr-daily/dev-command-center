---
name: trading-backtest-stress
description: "Run deterministic level-shift, scaling, lag, and noise stress scenarios; explain backtest limits and paper-only results. Research-only."
version: 1.0.0
author: Dev Command Center
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [trading, quant, backtest, stress, risk]
---

# Backtest and Stress

Use this skill to stress a researched pair and to explain why a backtest is not a forecast. The app's stress test is deterministic and research-only; it is not a cost-aware live backtest.

## What the app runs

- Base pair analysis with the project's OLS/ADF/Hurst/z/Kalman helpers.
- `level_shift_y`: adds a level shift to Y after 60% of the sample.
- `scale_y`: scales Y after 60% of the sample.
- `lag_x`: shifts X by one bar to test lead-lag sensitivity.
- `noise_y`: adds a deterministic sine disturbance to Y.

Each scenario is rerun through the same analysis. Compare base and scenario action, ADF p-value, Hurst, z-score, and hedge ratio. A blocked or changed result is information about fragility, not a failure of the trade idea.

## Backtest rules

- No look-ahead: use only information available at each decision point. Avoid full-sample parameter selection and then reporting the same sample as out-of-sample.
- Use walk-forward or a clean train/test split when possible. State the split and the tuning window.
- Include costs, spread, slippage, borrow/financing, and market impact where relevant. A gross signal is not a net strategy.
- Check position sizing, leverage, margin, liquidity, and execution assumptions. Stress the assumptions, not just the price path.
- Separate statistical significance from economic significance. A small p-value may not justify a trade after costs.
- Report sample size, windows, data vintage, corporate actions, and failures. Do not cherry-pick scenarios.
- Treat paper/simulated results as paper/simulated. Do not label them live or guaranteed.

## Output

- Base result and a scenario table: scenario, action, ADF, Hurst, z-score, hedge ratio, and what changed.
- A fragility summary: which assumptions the conclusion depends on.
- A "what this does not prove" list: live fills, costs, regime changes, liquidity, and model risk.
- A next-check plan: out-of-sample data, longer history, cost model, and a human review gate.

Use `trading.stress_test` for the deterministic scenarios. Do not claim a backtest profit or an executable edge without a cost-aware, out-of-sample evaluation.