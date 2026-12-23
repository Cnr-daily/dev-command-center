---
name: trading-market-research
description: "Research stock news and international market drivers with sources, timestamps, and evidence. Research-only; no prediction or execution."
version: 1.0.0
author: Dev Command Center
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [trading, research, news, macro, international]
---

# Market Research

Use this skill for stock news and changes in international markets: equities, FX, rates, commodities, and macro events. Produce a sourced digest, not a price call.

## Source hierarchy

1. Primary: exchange filings, central bank and regulator releases, company earnings/calls, official statistics, economic calendars.
2. Reputable wires and major financial press for context and confirmations.
3. Aggregators and social feeds only for leads; verify before using.

Record publisher, title, URL or reference, published time, and your retrieval time in UTC. Distinguish the event time from the publication time. If a source is paywalled, unclear, or unverifiable, say so.

## Workflow

1. Define the scope: instruments, regions, sectors, time window, and the decision the research supports.
2. Pull news and macro events. Search for the instrument, issuer, sector, currency, and relevant regions. Use specific dates and terms; avoid broad keyword sweeps that return noise.
3. Classify each item: earnings, guidance, M&A, regulation, litigation, geopolitics, commodity/supply, rates/currency, or macro data. Note expected vs. actual where available.
4. Link items to the market question. Separate direct instrument impact, sector impact, and macro/translation effect.
5. Check for conflicting reports, corrections, and older stories that may still be circulating. Prefer the latest corrected version.
6. Summarize: what changed, why it matters, what is uncertain, and what to monitor next.

## Output

- A short digest with dated bullets and source references.
- A "so what" line tied to the research question, with confidence and caveats.
- A "not a prediction" note when the request implies a price view.
- A next-check list: data release, earnings date, central bank decision, FX fix, or price level.

Do not invent citations, timestamps, or figures. Do not present a news headline as a trading signal. Do not give execution instructions. If the request asks for a trade or order, state that this is research-only and route it to the approved human workflow.