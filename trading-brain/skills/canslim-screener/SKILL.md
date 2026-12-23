---
name: canslim-screener
description: Screen US stocks using William O'Neil's CANSLIM growth stock methodology. Use when user requests CANSLIM stock screening, growth stock analysis, momentum stock identification, or wants to find stocks with strong earnings and price momentum following O'Neil's investment system.
---

# CANSLIM Stock Screener - Phase 3 (Full CANSLIM)

## Overview

This skill screens US stocks using William O'Neil's proven CANSLIM methodology, a systematic approach for identifying growth stocks with strong fundamentals and price momentum. CANSLIM analyzes 7 key components: **C**urrent Earnings, **A**nnual Growth, **N**ewness/New Highs, **S**upply/Demand, **L**eadership/RS Rank, **I**nstitutional Sponsorship, and **M**arket Direction.

**Phase 3** implements all 7 of 7 components (C, A, N, S, L, I, M), representing **100% of the full methodology**.

**Two-Stage Approach:**
1. **Stage 1 (FMP API + Finviz)**: Analyze stock universe with all 7 CANSLIM components
2. **Stage 2 (Reporting)**: Rank by composite score and generate actionable reports

**Key Features:**
- Composite scoring (0-100 scale) with weighted components
- **Finviz fallback** for institutional ownership data (automatic when FMP data incomplete)
- Progressive filtering to optimize API usage
- JSON + Markdown output formats
- Interpretation bands: Exceptional+ (90+), Exceptional (80-89), Strong (70-79), Above Average (60-69)
- Bear market protection (M component gating)

Read `references/scoring_overview.md` for the Phase 3.1 component weights, the weighted RS formula and the RS fallback hierarchy.

**Future Phases:**
- Phase 4: FINVIZ Elite integration → 10x faster execution

---

## When to Use This Skill

**Explicit Triggers:**
- "Find CANSLIM stocks"
- "Screen for growth stocks using O'Neil's method"
- "Which stocks have strong earnings and momentum?"
- "Identify stocks near 52-week highs with accelerating earnings"
- "Run a CANSLIM screener on [sector/universe]"

**Implicit Triggers:**
- User wants to identify multi-bagger candidates
- User is looking for growth stocks with proven fundamentals
- User wants systematic stock selection based on historical winners
- User needs a ranked list of stocks meeting O'Neil's criteria

**When NOT to Use:**
- Value investing focus (use value-dividend-screener instead)
- Income/dividend focus (use dividend-growth-pullback-screener instead)
- Bear market conditions (M component will flag - consider raising cash)

---

## Prerequisites

**API Requirements:**
- **FMP API key**. Check remaining quota and endpoint access separately. Ownership data may be restricted even with quota available.
  - Sign up: https://site.financialmodelingprep.com/developer/docs
  - Set via environment variable: `export FMP_API_KEY=your_key_here`

**Python Dependencies:**
- Python 3.9+
- `requests` (FMP API calls)
- `beautifulsoup4` (Finviz web scraping)
- `lxml` (HTML parsing)

**Installation:**
```bash
pip install requests beautifulsoup4 lxml
```

---

## Output

**Output Directory:** `reports/` (default) or custom via `--output-dir`

**Generated Files:**
- `canslim_screener_YYYY-MM-DD_HHMMSS.json` - Structured data for programmatic use
- `canslim_screener_YYYY-MM-DD_HHMMSS.md` - Human-readable report

**Report Contents:**
- Market Condition Summary (trend, M score, warnings)
- Top N CANSLIM Candidates (ranked by composite score)
- Component Breakdown for each stock (C, A, N, S, L, I, M scores with details)
- Rating interpretation (Exceptional+/Exceptional/Strong/Above Average)
- Quality warnings and data source notes
- Summary statistics (rating distribution)

**Rating Bands:**
- **Exceptional+ (90-100):** All components near-perfect, aggressive buy
- **Exceptional (80-89):** Outstanding fundamentals + momentum, strong buy
- **Strong (70-79):** Solid across components, standard buy
- **Above Average (60-69):** Meets thresholds with minor weaknesses, buy on pullback

---

### RS price data quality

The L calculator requires positive, finite, non-boolean closes at the exact
full-window and available 3m/6m/12m return endpoints. Missing or invalid consumed
stock or supplied benchmark closes produce `data_available: false`, an
`Unavailable` RS rating, and dated `data_gaps`. The zero score is an internal
placeholder, not measured weak performance. These candidates are excluded from
ranking; JSON metadata and Markdown warn when screening is incomplete. If no
rankable candidates remain and any candidate was excluded for RS price gaps,
the CLI exits with code 1 before writing reports. Unused interior closes do not
change returns, and bars are not dropped or compressed. Absent or insufficient
benchmark history retains the existing absolute-performance fallback and 20%
penalty. `--disable-rs` retains its explicit neutral L=50 behavior.

### Evaluation coverage

Both reports carry an `evaluation_coverage` block (`docs/dev/evaluation-coverage-contract.md`).
Read the ranking together with its `verdict`: `complete` means all required
components of the configured screen were evaluated for every requested symbol,
before the `--top` limit. Missing profile/quote, earnings, price history,
institutional ownership, market trend or RS benchmark evidence is counted under
`not_evaluated_reasons`. Displayed rows retain the existing scores, including
fallback scores; each row's `evaluation_unavailable` maps unavailable components
to reasons. An incomplete verdict makes the full-universe result undetermined.
A measured low score (including nonpositive annual EPS) remains evaluated.
Explicit `--disable-rs` excludes L from the required components; supported
Finviz ownership recovery and usable relative-strength fallback remain valid.
If the FMP ownership summary succeeds but the top-holder request fails, keep
the count and ownership percentage. The I score gets no superinvestor bonus,
`superinvestor_present` is null, and I is unavailable in coverage.
L counts as evaluated only when `l_component.rs_scoring_path` is
`weighted_relative` or `legacy_relative`. A benchmark too short for any period
window scores L on the penalized absolute path, so L stays unavailable.
A run where no stock could be fetched still writes both reports with verdict
`not_evaluable`, then exits 1; the RS price gap case above also exits 1.

### Zero-result reason codes

When the run ends with nothing ranked, the CLI prints one line
`ZERO_RESULT_REASON=<code>` to stderr and exits 1. CANSLIM never rejects a usable
stock by a threshold, so an empty ranking is always a data failure and there is no
exit-0 code. A run with at least one ranked symbol prints no code and exits 0, even
when coverage is partial.

| Code | Condition |
|---|---|
| `market_quote_fetch_failed` | the `^GSPC` quote came back empty |
| `market_quote_missing_required_field:price` | the quote has no usable S&P 500 price |
| `incomplete_evaluation` | no symbol could be evaluated, including the RS price gap exit |

### Volume and revenue evidence

For N, use a finite positive quote `avgVolume` when present. Otherwise reuse the
90-bar history already fetched for S: exclude its newest bar (which may be the
current session), then average the next 50 volumes. This is a defined 50-bar
reference, not a reproduction of the provider's average. Require all 50 values
to be finite nonnegative numbers and the mean to be positive; do not drop bad
rows or issue another request. JSON `avg_volume_source` names `quote` or
`history_50_excluding_newest`. With a usable average, current volume zero is
measured, but a missing or
invalid current volume/average makes N unavailable with `breakout_detected` and
`volume_ratio` null. A history acquisition failure keeps its original reason
when N depends on that history. Breakout requires volume ratio strictly > 1.4.

For A, missing or invalid revenue in any of the four annual statements, or a
zero opening revenue denominator, leaves revenue CAGR null. Keep the EPS-only
score, omit the unsupported buyback penalty, and mark A unavailable in coverage.
Measured flat revenue and ending-zero revenue still support the normal penalty.
Markdown names the unavailable check; an EPS-only high score is not a complete
annual-growth evaluation. Rerun prior analyses affected by these missing fields.


## Workflow

### Step 1: Verify API Access and Requirements

Check if user has FMP API key configured:

```bash
# Check environment variable
echo $FMP_API_KEY

# If not set, prompt user to provide it
```

**Requirements:**
- **FMP API key** with access to the required endpoints (see `references/fmp_api_endpoints.md`)
- **Python 3.9+** with required libraries:
  - `requests` (FMP API calls)
  - `beautifulsoup4` (Finviz web scraping)
  - `lxml` (HTML parsing)

**Installation:**
```bash
pip install requests beautifulsoup4 lxml
```

If API key is missing, guide user to:
1. Sign up at https://site.financialmodelingprep.com/developer/docs
2. Obtain an API key and check the plan limits
3. Set environment variable: `export FMP_API_KEY=your_key_here`

### Step 2: Determine Stock Universe

**Option A: Default Universe (Recommended)**
Use top 40 S&P 500 stocks by market cap (predefined in script):

```bash
python3 skills/canslim-screener/scripts/screen_canslim.py
```

**Option B: Custom Universe**
User provides specific symbols or sector:

```bash
python3 skills/canslim-screener/scripts/screen_canslim.py \
  --universe AAPL MSFT GOOGL AMZN NVDA META TSLA
```

**Option C: Sector-Specific**
User can provide sector-focused list (Technology, Healthcare, etc.)

**Estimating FMP requests**

With an empty cache, distinct stocks and successful first attempts, allow 3 shared
requests (`^GSPC` and `^VIX` quotes, `^GSPC` history) plus 8 per stock (profile,
quote, two statements, two histories, ownership summary and top holders).
That means **283 for 35 stocks and 323 for the default 40**, both over a
250-request allowance. A different `--rs-benchmark` adds one shared request.
`--disable-rs` skips that extra request and the 365-bar history per stock,
leaving 3 + 7 per stock and a neutral L score.

Start with a small `--max-candidates` and leave room for older 13F quarters,
legacy fallbacks and retries. Cache hits and early stops can reduce usage.
The CLI shows an estimate before screening and counts actual FMP attempts,
including failed requests. Both reports include these figures (JSON
`metadata.fmp_requests`). Finviz requests are separate. Check provider billing
in your account and review `evaluation_coverage` for missing data.

### Step 3: Execute CANSLIM Screening Script

Run the main screening script with appropriate parameters:

```bash
cd skills/canslim-screener/scripts

# Basic run (40 stocks, top 20 in report)
python3 screen_canslim.py --api-key $FMP_API_KEY

# Custom parameters
python3 screen_canslim.py \
  --api-key $FMP_API_KEY \
  --max-candidates 40 \
  --top 20 \
  --output-dir ../../../

# Custom RS benchmark (Phase 3.1)
python3 screen_canslim.py --rs-benchmark SPY

# Disable L component (saves per-stock 365-day fetch; L fixed at neutral 50)
python3 screen_canslim.py --disable-rs
```

**Script Workflow (Phase 3 - Full CANSLIM):**
1. **Market Direction (M)**: Analyze S&P 500 trend vs 50-day EMA (using real historical data for accurate EMA)
   - If bear market detected (M=0), warn user to raise cash
2. **S&P 500 Historical Data**: Fetch 52-week data for M component EMA and L component RS calculation
3. **Stock Analysis**: For each stock, calculate:
   - **C Component**: Quarterly EPS/revenue growth (YoY)
   - **A Component**: 3-year EPS CAGR and stability
   - **N Component**: Distance from 52-week high, breakout detection
   - **S Component**: Volume-based accumulation/distribution (up-day vs down-day volume)
   - **L Component**: 52-week Relative Strength vs S&P 500
   - **I Component**: Institutional holder count + ownership % (with Finviz fallback)
4. **Composite Scoring**: Weighted average with all 7 component breakdown
5. **Ranking**: Sort by composite score (highest first)
6. **Reporting**: Generate JSON + Markdown outputs

**Expected Execution Time (Phase 3):**
- 40 stocks: **~2 minutes** (additional 52-week history fetch per stock for L component)
- Finviz fallback adds ~2 seconds per stock (rate limiting)
- L component requires 365-day historical data for each stock

**Finviz Fallback Behavior:**
- Tries Finviz when FMP data cannot establish the ownership percentage
- Scrapes institutional ownership % from Finviz.com (free, no API key)
- If ownership remains unknown, the I component is unavailable in evaluation coverage
- User sees: `✅ Using Finviz institutional ownership for NVDA: 68.3%`

### Step 4: Read and Parse Screening Results

The script generates two output files:
- `canslim_screener_YYYY-MM-DD_HHMMSS.json` - Structured data
- `canslim_screener_YYYY-MM-DD_HHMMSS.md` - Human-readable report

Read the Markdown report to identify top candidates:

```bash
# Find the latest report

> Full detail preserved in `references/SKILL.md.full.md` (original lines 298-439).
