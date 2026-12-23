## Important Notes

### Language
- All analysis and output are in **English**
- Stock tickers remain in their standard (English) symbols

### Target Market
- Stock selection is **US-listed equities only**
- ADRs included

### Time Horizon
- Scenarios target **18 months**
- Described in 3 phases: 0-6 months / 6-12 months / 12-18 months

### Probability Allocation
- Base + Bull + Bear = **100%**
- Each scenario's probability is described with its rationale

### Second Opinion
- **Mandatory** (always invoke strategy-reviewer)
- Review results are reflected in the final judgment

### Output Location (Important)
- **Always** save under the `reports/` directory
- Path: `reports/scenario_analysis_<topic>_YYYYMMDD.md`
- Example: `reports/scenario_analysis_fed_rate_hike_20260104.md`
- Create the `reports/` directory if it does not exist
- **Must not save directly to the project root**

---

## Quality Checklist

Confirm the following before finalizing the report:

- [ ] Is the headline parsed correctly?
- [ ] Is the event type classification appropriate?
- [ ] Do the 3 scenario probabilities sum to 100%?
- [ ] Are the 1st/2nd/3rd-order impacts logically connected?
- [ ] Is the stock selection backed by concrete rationale?
- [ ] Is the strategy-reviewer review included?
- [ ] Is the final judgment reflecting the review documented?
- [ ] Is the report saved to the correct path?
