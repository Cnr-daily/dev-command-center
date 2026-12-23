
### track_institutional_flow.py

**Required:**
- `--api-key` or FMP_API_KEY environment variable

**Optional:**
- `--top N` - Return top N stocks (default: 50)
- `--min-change-percent X` - Minimum % ownership change (default: 10)
- `--min-market-cap X` - Minimum market cap in dollars (default: 1B)
- `--sector NAME` - Filter by sector
- `--min-institutions N` - Minimum institutional holders (default: 10)
- `--sort-by FIELD` - Sort by ownership_change/institution_count_change/dollar_value_change
- `--output FILE` - Output JSON file

### analyze_single_stock.py

**Required:**
- Stock ticker symbol (positional argument)
- `--api-key` or FMP_API_KEY environment variable

**Optional:**
- `--quarters N` - Number of quarters to analyze (default: 8)
- `--output FILE` - Output markdown report path

### track_institution_portfolio.py

**Required:**
- `--cik CIK` - Central Index Key of institution
- `--name NAME` - Institution name for report
- `--api-key` or FMP_API_KEY environment variable

**Optional:**
- `--top N` - Show top N holdings (default: 50)
- `--output FILE` - Output markdown report path

## Notable Institutional Investors to Track

### Tier 1 Superinvestors

| Investor | CIK | Strategy | Track Because |
|----------|-----|----------|---------------|
| Berkshire Hathaway (Warren Buffett) | 0001067983 | Value/Quality | Long-term compounders, patient capital |
| Baupost Group (Seth Klarman) | 0001061768 | Deep Value | Distressed opportunities, contrarian |
| Pershing Square (Bill Ackman) | 0001336528 | Activist/Value | Catalytic events, concentrated bets |
| Appaloosa Management (David Tepper) | 0001079114 | Value | Contrarian, high conviction |
| Third Point (Dan Loeb) | 0001040273 | Event-Driven | Catalyst-driven, activism |

### Tier 2 Quality Active Managers

| Fund Family | CIK | Strategy | Track Because |
|-------------|-----|----------|---------------|
| Fidelity Management | 0000315066 | Growth & Value | Large analyst team, quality research |
| T. Rowe Price | 0001113169 | Growth | Bottom-up research, growth focus |
| Dodge & Cox | 0000922614 | Deep Value | Contrarian, value-oriented |
| ARK Investment (Cathie Wood) | 0001579982 | Disruptive Innovation | High-conviction tech/innovation bets |

## Support & Resources

- FMP API Documentation: https://financialmodelingprep.com/developer/docs
- SEC 13F Filings Database: https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=13F
- WhaleWisdom (free tier): https://whalewisdom.com

## License

Educational and research purposes. See repository license for details.
