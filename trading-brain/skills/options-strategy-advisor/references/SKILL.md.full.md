
**Problem: IV not available**
- Solution: Use HV as proxy, note to user
- Ask user to provide IV from broker platform

**Problem: Negative option price**
- Solution: Check inputs (strike vs stock price)
- Deep ITM options may have numerical issues

**Problem: Greeks seem wrong**
- Solution: Verify inputs (T, sigma, r)
- Check if using annual vs daily values

**Problem: Strategy too complex**
- Solution: Break into legs, analyze separately
- Refer to references for strategy details

## Resources

**References:**
- `references/black_scholes_methodology.md` - Black-Scholes formulas, Greeks, and interpretation, plus the Step 3 and Step 4 implementation detail
- `references/strategy_analysis_examples.md` - P/L diagram, strategy-specific, earnings strategy and risk management examples (Steps 6 to 9)
- `references/analysis_report_template.md` - Full analysis report template and file naming
- `references/pricing_and_volatility_guidance.md` - Theoretical pricing limitations and volatility guidance
- `references/common_use_cases.md` - Four worked request flows

**Scripts:**
- `scripts/black_scholes.py` - Pricing engine and Greeks

**External Resources:**
- Options Playbook: https://www.optionsplaybook.com/
- CBOE Education: https://www.cboe.com/education/
- Black-Scholes Calculator: Various online tools for verification

---

**Version**: 1.0
**Last Updated**: 2025-11-08
**Dependencies**: Python 3.9+, numpy, scipy, requests
**API**: FMP API (optional; endpoint access depends on plan)

### Optional FMP evidence helpers

The Python helpers use the adjacent generated client and stable quote/profile/full-EOD endpoints, with shared retry, timeout and redaction behavior and no legacy HTTP fallback. Pass an explicit API key; endpoint access depends on your FMP plan. The manual model and the fixed-input `black_scholes.py` demonstration remain offline.

History accepts flat EOD rows or matching historical envelopes, excludes future dates and returns the newest requested sessions oldest first. It uses `adjClose` only for a consistently adjusted selection; otherwise provider `close` is used only when adjusted evidence is absent throughout. Provider close is not certified as adjusted. Invalid or mixed evidence returns `None`, as does an unavailable quote. Do not calculate a model from missing evidence.

`get_dividend_yield` retains the legacy `0.0` failure return and emits an **unverified zero fallback** warning. That fallback does not establish no dividend: supply a verified dividend yield as `OptionPricer(q=...)`. An explicit provider dividend of zero returns zero without the warning. No live endpoint access or option-market accuracy has been verified by offline tests.
