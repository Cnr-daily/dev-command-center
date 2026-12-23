
✅ **Strong Pair (Enter):**
- Correlation > 0.80
- P-value < 0.03
- Half-life 20-60 days
- |Z-score| > 2.0
- Economic linkage (same sector/industry)

⚠️ **Marginal Pair (Caution):**
- Correlation 0.70-0.80
- P-value 0.03-0.05
- Half-life > 60 days
- |Z-score| 1.5-2.0

❌ **Weak Pair (Avoid):**
- Correlation < 0.70
- P-value > 0.05
- Half-life > 90 days or undefined
- No economic linkage

### Exit Conditions

**Primary Exit:**
- Z-score crosses 0 (spread reverts to mean)
- Close both legs simultaneously

**Stop Loss:**
- |Z-score| > 3.0 (extreme divergence, possible structural break)
- -5% loss on spread
- Exit immediately

**Time-Based:**
- No mean reversion after 90 days (or 3× half-life)
- Free capital for better opportunities

## Troubleshooting

### No pairs found

**Solutions:**
- Lower `--min-correlation` to 0.65
- Expand stock universe (try different sector)
- Increase `--lookback-days` to 1095 (3 years)

### API rate limit exceeded

**Solutions:**
- Wait for your plan's daily quota to reset
- Cache screening results (JSON files)
- Upgrade your FMP plan (see FMP pricing)

### All z-scores near zero

**Normal:** Pairs in equilibrium, no trade signals
**Action:** Check back later or expand universe

### Pair correlation broke down

**Causes:** Corporate events, M&A, business model changes
**Detection:** Recent correlation << historical correlation
**Action:** Exit pair, remove from watchlist

## Integration with Other Skills

**Backtest Expert:**
- Test pair trading strategies historically
- Optimize entry/exit thresholds
- Validate robustness

**Sector Analyst:**
- Identify sectors in rotation
- Screen for pairs within leading sectors

**Technical Analyst:**
- Confirm individual stock trends
- Check support/resistance before entry

**Portfolio Manager:**
- Track multiple pair positions
- Monitor overall market-neutral exposure

## Resources

**Documentation:**
- `references/methodology.md` - Statistical arbitrage theory
- `references/cointegration_guide.md` - Cointegration testing guide

**FMP API:**
- API Docs: https://financialmodelingprep.com/developer/docs
- Historical Price API: `/stable/historical-price-eod/dividend-adjusted` (preferred, `adjClose`), falling back to `/stable/historical-price-eod/full` (unadjusted `close`) and v3
- Stock Screener API: `/stable/company-screener`

**Academic Papers:**
- Engle & Granger (1987): "Co-Integration and Error Correction"
- Gatev et al. (2006): "Pairs Trading: Performance of a Relative-Value Arbitrage Rule"

## License

Educational and research use. Trade at your own risk. Past performance does not guarantee future results.

---

**Version:** 1.0
**Last Updated:** 2025-11-08
**Dependencies:** Python 3.9+, pandas, numpy, scipy, requests, `statsmodels>=0.14,<0.15`
**API:** FMP API (key required; plan access unverified)
