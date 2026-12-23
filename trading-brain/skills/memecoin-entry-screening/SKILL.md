---
name: memecoin-entry-screening
description: "Screen meme coins before entry with screener filters, holder/developer checks, red flags, and exit rules. Research only; no orders."
version: 1.0.0
author: Dev Command Center
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [trading, crypto, memecoins, screening, research]
---

# Memecoin Entry Screening

Use this when someone asks how to find or evaluate a meme coin before it moves, or
how to judge a "before it pumps" video. It is a research and risk screen, not a
trade ticket. It never places an order and never predicts a pump.

## What the source videos actually say

Transcripts were read from five videos (one was unavailable; see
`references/sources.md`). They converge on a workflow, not an edge:

1. Pick a terminal/screener (Axiom, Photon, DEXScreener) and a chain (Solana in
   almost all of them), then use the new-pairs, final-stretch, or migrated tab.
2. Filter hard so you are looking at coins with volume and holders, not the
   thousands of launches per day.
3. Check liquidity, market cap, transactions, holders, dev/sniper/bundle
   concentration, and whether the liquidity is locked.
4. Wait for a pullback or a narrative that is already spreading, then enter small
   with a written exit plan.
5. Take partial profits quickly and move on. Most of these videos treat holding
   as the exception, not the plan.

Nothing in them demonstrates that any filter predicts a pump. They show the
author's own selected trades and paper/P&L examples. That is survivorship-biased
evidence: the losers are not on screen.

## Screen order

Work in this order. Stop at the first hard fail; do not negotiate with it.

1. Universe. One chain, one or two quote tokens you can actually trade. Turn off
   launchpads/platforms you do not want to see. Choose new pairs for speed or
   migrated/final stretch for a token that already survived its first hours.
2. Age. Videos use minutes to about a week (15 min, 30 min, 1 h, 7 d are common).
   Prefer age plus visible activity over brand-new zero-volume pairs.
3. Liquidity. A minimum quote size (videos use roughly $1k to $11k) is only a
   floor. Then check LP lock or expiry and whether you could actually sell size.
   A thin pool can show a big price move and still be unsellable.
4. Market cap. Spawn is often a few thousand; examples in the videos range from
   $4k to six figures. A low cap is an opportunity only if there is real flow.
5. Activity. Transactions, volume, fees paid, unique visitors, holder count.
   Illustrative thresholds in the videos: >=4 transactions, >=$45k 1-hour volume,
   >200 1-hour transactions, >=10 recent visitors, >=8 holders. Treat these as
   starting points, not standards; tool labels and defaults change.
6. Holder concentration. Top-10, dev, sniper, insider, and bundle percentages.
   The videos use dev caps around 20% (one video is "generous" at 50%) and
   top-10 around 40%. Tighten when you are new or size is meaningful. A 5%
   cluster is the level at which one group can move the chart.
7. Bundles and wallets. Use a bubble map plus holder list. Look for clusters of
   fresh wallets, odd or identical buy sizes arriving together, and one wallet
   holding many duplicated tokens. Fresh wallets and bundled launches are not
   automatically scams, but they concentrate exit risk.
8. Narrative and attention. Where did the story come from: a short-video trend, a
   celebrity post, an animal or object, a charity angle. Attention is the actual
   catalyst in these videos. Track wallets and social posts if you want, but
   assume some promotion is paid or coordinated.
9. Entry. Wait for a pullback or failed breakdown. Fibonacci retracement around
   50-65% is the common "golden zone" in these videos; entries below a known
   large holder's average are also used. Avoid buying green candles or a
   top-lift, and avoid a flat spawn floor.
10. Exit before entry. Name the target, the partial, the invalidation, and the
    time you will check again. Take partials early, clip aggressively, and be
    willing to be flat.

## Red flags

- Dev or a small group holds a large share (use 20% as a default suspicion,
  50% as a clear avoid for most sizes), or the top holders are a bundle.
- Many fresh wallets, identical buy amounts, or bot/dev wallets at launch.
- Copycat or vampire tokens of an existing name; bundled "mayhem" launches.
- No volume, no transactions, or a market cap pinned at the spawn floor.
- One wallet controlling many "holders", or a holder list that looks duplicated.
- Simultaneous buys and sells that look like a bundler timing an exit.
- A charity or "give away" narrative with no verifiable treasury or fee flow.
  Assume fees go to the deployer until shown otherwise.
- The token gets rugged while you are watching it. That is a normal outcome, not
  a glitch.

## Position and psychology

- Size so a total loss is irrelevant; the videos use 0.25-2 SOL per scalp and
  1 SOL examples. Small, repeatable 20-50% moves beat one large guess.
- Do not overtrade from boredom. A quiet market usually means a quiet session or
  low macro volume (weekends, flat Bitcoin), not no opportunity. Wait on the
  migrated/final-stretch tab for a real runner instead of forcing trades.
- Do not top-blast. Patience and a written plan are the stated edges; the
  videos themselves show missed and faded setups.
- Journal every trade: entry zone, size, why, exit, result. Review before the
  next session. Trading with other people gives more eyes, but it is not an edge.
- Keep a "moon bag" only if the thesis is still intact. The same setup produces
  both 3x and zero in these examples.

## What this does not prove

- No cost-aware backtest. Slippage, MEV, sandwiching, bundle competition, and
  liquidity impact are not modeled. A filter screen is not a strategy evaluation.
- Base rates are brutal: most launched tokens go to zero. "95% get rugged"
  appears in one video as a claim; treat it as a warning, not a measured fact.
- Video P&L is selected, often paper or illustrative, and not audited.
- Filters remove obvious junk. They do not identify winners, and scanning
  thousands of tokens guarantees some look attractive by chance (multiple
  comparisons).

## Output for a screening note

Return: claim, evidence (source, chain, UTC timestamp, tool, snapshot values),
data_status (live, derived, or simulated), assumptions, risk, confidence, and
next_check. Include pair, market cap, liquidity, age, top-10/dev/sniper/bundle
percentages, holder count, LP lock status, narrative source, planned entry zone,
invalidation, exit plan, and position size. State that no order was placed and
that execution requires a separate approved path.

## Failure modes to check

- Short windows, thin liquidity, or wash trading creating fake activity.
- Confusing a KOL buy or a viral post with a durable narrative.
- Mid-price versus last trade, stale quotes, and corporate-action-style events
  (token migrations, airdrops) changing the chart.
- Mistaking correlation (someone bought) for causation (the story will work).
- Treating one creator's filter as universal across chains, quotes, and tools.