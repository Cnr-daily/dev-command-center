---
name: trading-price-monitor
description: "Monitor changes in international market prices with UTC timestamps, alignment, staleness checks, and clear alerts. Research-only; no execution."
version: 1.0.0
author: Dev Command Center
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [trading, monitoring, prices, utc, alerts]
---

# Price Monitor

Use this skill when watching changes in international market prices: FX, equities, indices, commodities, and crypto. The output is a monitored-change report or an alert decision, not an order.

## Data rules

- Use one consistent feed and timestamp convention. Prefer UTC for comparison; display local time only as a secondary label.
- Record source, instrument, quote currency, price units, timestamp, and whether the print is a last trade, bid, ask, or midpoint.
- Align series by timestamp with a nearest/merge_asof-style rule. State the tolerance and what happens on gaps. Do not silently interpolate across long gaps.
- Check for stale quotes, zero/empty prints, duplicate timestamps, out-of-order bars, splits, dividends, and currency conversion changes.
- For FX, distinguish spot, forward, and crossed rates. For equities, adjust for corporate actions or state that prices are unadjusted.
- For crypto, note 24/7 trading and exchange-specific spreads; for FX/equities, note session closes and holidays.

## Monitoring loop

1. Define the watchlist, change thresholds, volatility context, and alert cooldown.
2. Fetch the latest observation and a comparison point (previous close, prior bar, or a fixed lookback).
3. Compute change, percent change, and deviation from a baseline. Use robust denominators and handle zero/near-zero prices.
4. Check data quality: age, spread, gaps, and outliers. Flag stale or unreliable data before flagging a move.
5. Decide: normal, watch, alert, or data-quality failure. Include the evidence and the next check.
6. Log the observation with timestamp and source; avoid secrets and full transcripts.

## Output

- Instrument, price, timestamp UTC, comparison, change %, and data status.
- A short explanation of whether the move is material relative to volatility/session context.
- An alert only when the threshold and data-quality checks pass.
- A next-check line and any caveats (thin liquidity, holiday, stale feed, corporate action).

Do not present a synthetic or derived quote as a live market print. Do not place orders. If the feed is unavailable, say unavailable and name the fallback or next check.