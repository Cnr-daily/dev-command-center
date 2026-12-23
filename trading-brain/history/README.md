# Decision journal

`decisions.jsonl` is appended by `trading.decide`: one redacted JSON object per line, one paper decision per entry.

- Contains pair, broker, market, action, autonomy, estimated win/loss, reward-risk, timespan, initial investment, skill names/paths and hashes, guard state, news sources/bias/confidence and up to three headlines, data hash/count, quant metrics, execution disabled, and authority fields.
- Omits credentials, full price arrays, secrets, and process transcripts.
- Local-only and gitignored; it is not committed.
- This folder is separate from `skills/`; the skills remain the guardrail database.
- No order was placed. A human or approved execution layer remains final.