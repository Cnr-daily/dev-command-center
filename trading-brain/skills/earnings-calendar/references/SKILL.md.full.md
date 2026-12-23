
If API access is unavailable or user chooses to skip API:

**Provide Instructions for Manual Entry**:

```
Since FMP API is not available, you can manually gather earnings data:

1. Visit Finviz: https://finviz.com/screener.ashx?v=111&f=cap_midover%2Cearningsdate_nextweek
2. Or Yahoo Finance: https://finance.yahoo.com/calendar/earnings
3. Note down companies reporting next week

Please provide the following information for each company:
- Ticker symbol
- Company name
- Earnings date
- Timing (BMO/AMC/TAS)
- Market cap (approximate)
- Sector

I will format this into the standard earnings calendar report.
```

**Process Manual Input**:
1. Parse user-provided earnings data
2. Organize by date, timing, and market cap
3. Generate report using same template
4. Note in report: "Data Source: Manual Entry"

## Use Cases and Examples

Read `references/use_cases.md` for four worked use cases: weekly review, a specific day, mega-cap focus, sector focus.

## Troubleshooting

### Problem: API key not working

**Solutions**:
- Verify API key is correct (copy-paste carefully)
- Check if API key is active (login to FMP dashboard)
- Ensure no extra spaces before/after key
- Try generating new API key from FMP dashboard

### Problem: Script returns empty results

**Solutions**:
- Verify date range is in future (not past dates)
- Check date format is YYYY-MM-DD
- Try wider date range (e.g., 14 days instead of 7)
- Verify companies actually have announced earnings dates for that week

### Problem: Missing major companies

**Solutions**:
- Company may not have announced earnings date yet
- Some companies announce dates very late (1-2 days before)
- Cross-reference with company investor relations website
- Market cap may have dropped below $2B threshold

### Problem: Rate limit hit (429 error)

The client waits 60 seconds and retries once after HTTP 429. If the fetch still fails, skip report generation. Check your remaining quota against the request budget above and rerun the full date range once capacity is available. A shorter run covers only those dates and cannot serve as the weekly report.

### Problem: Script execution error

**Solutions**:
- Verify Python 3 is installed: `python3 --version`
- Install the skill's dependencies: `pip install -r skills/earnings-calendar/requirements.txt` (a missing `requests` makes the script print "ERROR: requests library not found" to stderr and exit with status 2, with the full `requirements.txt` path in the message)
- Check script has execute permissions: `chmod +x fetch_earnings_fmp.py`
- Run with python3 explicitly: `python3 fetch_earnings_fmp.py ...`

## Best Practices

Read `references/best_practices_and_security.md` (section "Best Practices") for the Do's and Don'ts list.

## Security Notes

Read `references/best_practices_and_security.md` (section "Security Notes: API Key Security") for API key handling guidance per environment.

## Resources

Read `references/resource_links.md` for FMP documentation links, supplementary sources and the skill resource list.

---

## Summary

This skill provides a reliable, API-driven approach to generating weekly earnings calendars for US stocks. By using FMP API, it ensures structured, accurate data with additional insights like EPS/revenue estimates. The multi-environment support makes it flexible for CLI, Desktop, and Web usage, while the fallback mode ensures functionality even without API access.

**Key Workflow**: Date Calculation → API Key Setup → API Data Retrieval → Processing → Report Generation → QA → Delivery

**Output**: Clean, organized markdown report with earnings grouped by date/timing/market cap, including summary statistics and trading considerations.
