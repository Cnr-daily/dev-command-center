---
name: trading-pair-discovery
description: "Discover candidate mean-reversion pairs with cointegration, hedge ratios, ADF, Hurst, z-score, and multiple-testing caution. Research-only."
version: 1.0.0
author: Dev Command Center
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [trading, quant, cointegration, pairs, statsmodels]
---

# Pair Discovery

Use this skill to find candidate mean-reversion pairs in a supplied universe. The output is a ranked research list, not a trade recommendation.

## Data preparation

- Use aligned, equal-length numeric series with at least 20 points. State the sampling interval, timezone, currency, and corporate-action handling.
- Remove obvious bad prints, duplicates, and gaps; do not hide structural breaks.
- Check for non-stationarity in each leg. Cointegration is a relationship between non-stationary series, not a claim that either series is stable.
- Use a consistent hedge direction. Record which leg is Y and which is X; the hedge ratio changes if you swap them.

## Method

1. Regress Y on X (or use the project's OLS/Kalman helper) and inspect the residual.
2. Test the residual for stationarity with ADF. A low p-value supports a stationary residual, but the test has assumptions and low power in short samples.
3. Compute Hurst to characterize mean-reversion vs. trending behavior. Treat Hurst as one signal, not proof.
4. Compute the hedge ratio, z-score, and current spread state. Use the project's window and thresholds consistently.
5. Consider DTW only for shape/timing comparisons; it does not establish cointegration.
6. Rank candidates, then penalize multiple comparisons. Testing many pairs increases false positives; report the number of tests and prefer out-of-sample or economic rationale.

## Interpretation

- `eligible` in the app means ADF p < 0.05 and Hurst < 0.5. It is a research screen, not a trading approval.
- A low ADF p-value can be driven by a short sample, structural breaks, or omitted variables. Check stability and robustness.
- A high Hurst can indicate trending behavior; a low Hurst can indicate mean reversion or noise. Inspect the spread and residuals.
- Hedge ratios are sample estimates. Check stability across windows and out-of-sample data.
- Correlation is not cointegration. Two series can move together without a stable spread.
- Costs, liquidity, borrow, and execution are outside this analysis. A statistically eligible pair may still be untradeable.

## Output

- Candidate list with pair, direction, hedge ratio, ADF p-value, Hurst, z-score, and sample size.
- A clear note on the number of pairs tested and multiple-comparison risk.
- The strongest candidate plus a "why not trade yet" risk line.
- Next checks: longer sample, out-of-sample split, stability across windows, liquidity, and cost model.

Use the read-only `trading.discover_pairs` and `trading.quant` tools for calculations. Do not connect to a broker or place orders.