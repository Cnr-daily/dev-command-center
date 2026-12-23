**Solution:** Criteria may be too restrictive
- Relax P/E threshold (increase from 20)
- Lower dividend yield requirement (decrease from 3.5%)
- Reduce dividend growth requirement (decrease from 5%)
- Check market conditions (bear markets may have fewer qualifiers)

A run with no stocks prints one `ZERO_RESULT_REASON=<code>` line to stderr. Exit 0 with
`all_candidates_rejected` means every candidate was evaluated and rejected by the criteria (a quiet
day; no output file is written). Exit 1 means a data failure ended the run empty:
`universe_fetch_failed`, `universe_empty`, `universe_missing_required_field:<symbol|price|lastAnnualDividend>`
(FMP-only mode) or `incomplete_evaluation` (some candidate never reached an explicit threshold
rejection: a failed, empty or wrongly shaped response, a rate limit, or a FINVIZ symbol without a usable quote). A plan-restricted endpoint exits 1 with the
code of the stage that failed. The FINVIZ pre-screen failure keeps its existing ERROR and exit 1.
See `docs/dev/provider-contracts.md`.

### Script runs slowly
**Expected behavior:** Script includes 0.3s delay between API calls for rate limiting
- 100 stocks analyzed = ~8-10 minutes
- First 20-30 qualifying stocks usually found within first 50-70 analyzed

## Performance & Cost Optimization

Read `references/performance_and_cost.md` for API call comparison and cost analysis.

## Version History

- **v1.1** (November 2025): Added FINVIZ Elite integration for two-stage screening
- **v1.0** (November 2025): Initial release with comprehensive multi-phase screening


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

For growth and the yield numerator, group the latest N regular payments at a stable supported cadence (12 monthly, 4 quarterly, 2 semiannual or 1 annual) into equal payment-year buckets. Require enough full buckets for the requested CAGR. Infer cadence only from ex-date intervals, within distinct +/-20% median-gap bands; per-row provider `frequency` labels never veto an interval-supported cadence because they are inconsistent (a normal quarterly payment can be tagged `Irregular`). Require individual gaps within 0.5..1.5 nominal intervals and matched payments N places apart within 365.25 +/-31 days. For semiannual payers only, allow a matched-year spacing outside that band when the selected window covers exactly the requested consecutive calendar years with exactly two regular payments per year across the supplied history, and every selected row explicitly identifies a semiannual frequency. Keep the individual-gap and freshness checks; absent or conflicting frequency evidence does not qualify for this exception. Reject unsupported cadences, duplicate regular dates, missing-payment gaps and stale last payments (one interval plus min(31 days, half an interval)). If that check fails and recent rows contain `Irregular`-labelled payments, retry once without them (treated as supplementals) and report `dividend_supplementals_excluded`; if the retry also fails the analysis stays unavailable. This retains current ordinary raises without fixed 365-day boundary artifacts. These supported bounds are not proof of data completeness. The separate stability score uses regular cash in available completed calendar years, with streaks broken at year gaps.

Read `annual_dividend_basis` in result rows and JSON metadata (`regular_payment_year`). The value CLI also prints the basis; this is a latest regular-payment year, not a literal fixed-day TTM or a forward dividend.
