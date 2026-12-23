
**FMP Free Tier Limits:**
- 250 requests/day (rate limit; the stock-screener endpoint itself is not included — see `docs/en/getting-started.md#fmp-plans`)
- Each stock analyzed requires 6 API calls (quote, dividend, prices, income, balance, cashflow, metrics)
- Maximum ~40 stocks per day in FMP-only mode on a plan that includes the screener

**Solutions:**

**1. Use FINVIZ Two-Stage Approach (RECOMMENDED)**
```bash
python3 skills/dividend-growth-pullback-screener/scripts/screen_dividend_growth_rsi.py --use-finviz
```
- FINVIZ pre-screening: 1 API call → 10-50 candidates (already filtered by RSI)
- FMP analysis: 6 calls × 10-50 stocks = 60-300 FMP calls
- **Advantage**: FINVIZ RSI filter dramatically reduces candidates, staying within FMP limits

**2. Limit FMP-Only Candidates**
```bash
python3 skills/dividend-growth-pullback-screener/scripts/screen_dividend_growth_rsi.py --max-candidates 40
```

**3. Wait 24 Hours for Rate Limit Reset**
- FMP resets at UTC midnight

**4. Upgrade to FMP Paid Plan**
- See `site.financialmodelingprep.com/pricing-plans` in a browser for current plans and limits

**Note:** The FINVIZ RSI pre-filter typically narrows the universe to 10-30 symbols, which keeps the request count low. The stock-screener endpoint used by FMP-only mode is plan-gated (see above).

### RSI Calculation Errors

**Issue:** "Insufficient price data for RSI calculation"

**Cause:** Stock has less than 30 days of trading history (IPO or inactive)

**Solution:** Script automatically skips stocks with insufficient data. No action needed.

## Combining with Other Skills

**Pre-Screening Context:**
1. **Market News Analyst** → Identify sector rotations or market pullbacks
2. **Breadth Chart Analyst** → Confirm broader market oversold conditions
3. **Economic Calendar Fetcher** → Check for upcoming rate decisions or macro events

**Post-Screening Analysis:**
1. **Technical Analyst** → Analyze individual stock charts for qualified candidates
2. **US Stock Analysis** → Deep dive on specific stocks before entry
3. **Backtest Expert** → Validate RSI + dividend growth strategy historically

**Example Workflow:**
```
1. Market News Analyst: "Market pulled back 5% this week on Fed hawkish comments"
2. Breadth Chart Analyst: Confirms market oversold (S&P breadth weak)
3. Dividend Growth Pullback Screener: Finds 8 quality dividend growers with RSI <35
4. Technical Analyst: Analyze top 3 candidates for support levels and entry timing
5. Execute: Enter scaled positions with 6-12 month time horizon
```

## Resources

### scripts/

**screen_dividend_growth_rsi.py** - Main screening script
- Integrates FMP API for fundamental data
- Calculates 14-period RSI from historical prices
- Applies multi-phase filtering and ranking
- Outputs JSON and markdown reports

### references/

**rsi_oversold_strategy.md** - RSI indicator explanation
- How RSI identifies oversold conditions
- Difference between extreme oversold (<30) vs. early pullback (30-40)
- Combining RSI with fundamental analysis
- False positive management and risk mitigation

**dividend_growth_compounding.md** - Dividend growth mathematics
- Power of 12%+ dividend CAGR over time
- Yield vs. growth trade-offs
- Historical examples (MSFT, V, MA, AAPL)
- Quality characteristics of dividend growth stocks

**fmp_api_guide.md** - API usage documentation
- API key setup and management
- Endpoint documentation for screening
- Rate limiting strategies
- Error handling and troubleshooting

---

**Disclaimer:** This screening tool is for informational purposes only. Past dividend growth does not guarantee future performance. Conduct thorough due diligence before making investment decisions. RSI oversold conditions do not guarantee price reversals - stocks can remain oversold for extended periods.


## Shared FMP client

FMP data access uses the bundled generated `scripts/fmp_client.py`. Existing CLI
key/environment precedence, financial calculations and successful output shapes
are preserved. The migrated paths use stable endpoints only; a denied or failed
stable request does not fall back to retired v3 URLs. The shared client masks raw
and URL-encoded key echoes, retries malformed JSON once, and retries a 429 once
with a 60-second wait before stopping on a repeated rate limit. FINVIZ, where
used, remains a separate client.

## Regular dividend eligibility and annual basis

Exclude explicitly special, supplemental, one-time and extra payments identified by label/frequency; do not infer specials from a large ordinary raise. Ignore future ex-dates before consuming amounts. Missing, boolean, nonnumeric, non-finite or non-positive eligible regular amounts make the analysis unavailable rather than silently becoming zero. Provider completeness, split/FX adjustment and unlabelled special detection are not certified here.

Use the latest four consecutive available completed calendar years for the three-year CAGR and annual yield numerator. Exclude every year at or after the evaluation year, including future declarations; do not compress missing years into a three-year interval or a continuous growth streak. Current-year partial cash is not an annual total. An optional Python `as_of` date makes historical tests deterministic; the CLI keeps its current-date behavior. The latest available year is not proof of freshness or complete provider history.

Read `annual_dividend_basis` in result rows and JSON metadata (`regular_completed_calendar_year`). The Markdown report explains the completed-calendar-year basis.
