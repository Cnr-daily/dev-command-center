#### Futures positions (contracts / multiplier / direction)

A thesis whose `position.asset_type == "futures"` (or `quantity_unit ==
"contracts"`) is a **futures** thesis. Futures theses use `quantity` /
`quantity_remaining` (whole contracts — no fractional contracts) instead of
`shares` / `shares_remaining`, carry a `direction` (`LONG` or `SHORT`) and a
`multiplier`, and every P&L computation (`close`, `terminate`, `trim`) applies
`(exit_price - entry_price) × multiplier × quantity × sign` (sign = +1
LONG, −1 SHORT) instead of the equity per-unit formula. `close` / `terminate`
/ `trim` / `open-position` all dispatch on `position.asset_type` automatically
— no separate futures subcommands for those four operations. **USD-denominated
contracts only** — there is no FX conversion in the P&L path, so a non-USD
`contract_spec.currency` is rejected outright rather than computing P&L in
the wrong currency's magnitude.

**Attach a futures-position-sizer SIZED report** (step 6 of the Shapiro
contrarian pipeline — futures-position-sizer → trader-memory-core):

```bash
python3 .../trader_memory_cli.py store --state-dir state/theses/ \
  attach-futures-position <id> --report reports/futures_position_es_2026-05-10.json
```

Rejects a `NO_TRADE` report (`sizing_status != "SIZED"`), an invalid
`direction`, a non-positive/fractional `contracts` count, a non-finite/non-positive
`contract_spec.multiplier`, or a non-USD `contract_spec.currency`.
Re-attach status guard is `IDEA`/`ENTRY_READY` **only** — stricter than
equity's `attach-position` (which also allows `ACTIVE`): re-attaching a
futures position on `ACTIVE` would silently overwrite the entire position
dict including `direction`, flipping the sign of every subsequent P&L
computation. Correcting an already-open futures position needs a fresh
thesis (or a future dedicated "amend" operation) — not a re-attach.

**Direct open, no attach** (build the position from CLI flags instead of a
SIZED report — `--contract-currency` is **required** here since there is no
`contract_spec` to read a currency from, and must be `USD`):

```bash
python3 .../trader_memory_cli.py store --state-dir state/theses/ open-position <id> \
  --actual-price 5000 --actual-date 2026-05-10 \
  --contracts 2 --multiplier 50 --direction SHORT --contract-symbol ES \
  --contract-currency USD
```

**Trim / close / terminate** — same subcommands as equity, `--contracts-sold`
in place of `--shares-sold`:

```bash
python3 .../trader_memory_cli.py store --state-dir state/theses/ trim <id> \
  --contracts-sold 1 --price 4950.00 --date 2026-05-12
python3 .../trader_memory_cli.py store --state-dir state/theses/ close <id> \
  --exit-reason target_hit --actual-price 4900.00 --actual-date 2026-05-15
```

Python: `thesis_store.attach_futures_position(state_dir, thesis_id, report_path)`,
`thesis_store.open_position(state_dir, thesis_id, actual_price, actual_date, contracts=..., multiplier=..., direction=...)`.

**Link related reports:**

Use `thesis_store.link_report(state_dir, thesis_id, skill, file, date)` to cross-reference analysis documents.

### 4. Review — Check due dates and monitoring status

```bash
python3 skills/trader-memory-core/scripts/trader_memory_cli.py review \
  --state-dir state/theses/ review-due --as-of 2026-04-15
```

List theses with `next_review_date <= as_of`. Use with kanchi-dividend-review-monitor triggers (T1-T5) for systematic review.

### 5. Postmortem — Close and reflect

```bash
python3 skills/trader-memory-core/scripts/trader_memory_cli.py review \
  --state-dir state/theses/ postmortem th_aapl_div_20260314_a3f1
```

Generate a structured postmortem in `state/journal/`. MAE/MFE means Maximum Adverse/Favorable Excursion.

The CLI postmortem command stays offline and leaves MAE/MFE null. For optional price-backed metrics, Python callers explicitly pass `FMPPriceAdapter()` as `price_adapter` to `thesis_review.generate_postmortem(...)` (or `compute_mae_mfe`). The adapter reads `FMP_API_KEY`, or accepts an explicit `api_key`, and uses this skill's generated client for the exact inclusive date range on FMP's stable full-history endpoint; there is no v3 fallback. Install `requirements.txt` first, including `requests`. Shared transport rules apply: 30-second request timeout, 0.3-second minimum interval within a client, one 60-second retry on HTTP 429, and redacted failure diagnostics. Each adapter call closes its owned session.

Prices are sorted oldest first and clipped to the requested dates. The adapter prefers a supplied `adjClose`, otherwise uses `close`; it does not assert that a provider `close` is adjusted. Invalid dates, duplicate in-range dates, mismatched symbols, and nonnumeric/nonfinite/nonpositive prices are rejected. Empty history or failed/invalid evidence leaves MAE/MFE null in the review; it is not a zero-excursion result.

Record the lessons learned on a CLOSED or INVALIDATED thesis with `record-lessons`. This produces the `lessons_log_entry` of the `trade-memory-loop` lessons step; the text lands in `outcome.lessons_learned`.

```bash
python3 skills/trader-memory-core/scripts/trader_memory_cli.py store \
  --state-dir state/theses/ record-lessons th_aapl_div_20260314_a3f1 \
  --text "Sized too large into earnings; cut the position before the print."
```

Use `--file PATH` (UTF-8) instead of `--text` for multi-line text, and `--text="..."` when the text starts with `-`. If a lesson already exists the command refuses; pass `--append` to add a line or `--replace` to overwrite. Keep one plain paragraph per lesson, because lists and blank lines render as separate Markdown blocks in the monthly report. Re-run `review postmortem` afterwards to refresh the journal report; `review monthly-report --month YYYY-MM` lists the lessons under "Top Lessons".

**Summary statistics:**

```bash
python3 skills/trader-memory-core/scripts/trader_memory_cli.py review \
  --state-dir state/theses/ summary
```

Shows win rate, average P&L%, and per-type breakdown across all closed theses.

## Output Format

### Thesis YAML (state/theses/)

Each thesis is a YAML file with:
- Identity: thesis_id, ticker, created_at
- Classification: thesis_type, setup_type, catalyst
- Lifecycle: status, status_history
- Entry/Exit: target prices, actual prices, conditions
- Position: shares (fractional supported), value, risk (from position-sizer or `open-position --shares`); or, for futures, quantity/multiplier/direction/contract_spec (from futures-position-sizer or `open-position --contracts`)
- Monitoring: review dates, triggers, alerts
- Origin: source skill, screening grade, raw provenance
- Outcome: P&L, holding days, MAE/MFE, lessons learned

### Index (state/theses/_index.json)

Lightweight index for fast queries without loading full YAML files.

### Journal (state/journal/)

Postmortem markdown reports: `pm_{thesis_id}.md`.

## Supported Python Read and Validation API

Use these public functions from `scripts/thesis_store.py` for replay and other
Python consumers:

```python
from pathlib import Path
import thesis_store

thesis = thesis_store.get(Path("state/theses"), thesis_id)
thesis_store.validate_thesis(thesis)
```

- `get(state_dir, thesis_id)` loads fresh YAML data without modifying the thesis
  file or index. It does not validate the loaded content. Missing files raise
  `FileNotFoundError`; malformed YAML raises `yaml.YAMLError`.
- `validate_thesis(thesis)` checks the JSON Schema and business invariants,
  returns `None` on success, and raises `ValueError` on validation failure.
  It does not mutate the input or write state.
- Validate loaded or normalized records explicitly before relying on their
  schema and business invariants. Keep consumers on these supported functions;
  underscore-prefixed helpers are internal implementation details.

## Key Principles

- **Forward-only transitions**: IDEA → ENTRY_READY → ACTIVE → CLOSED (no backtracking)
- **Raw provenance**: All original screener data preserved in `origin.raw_provenance`
- **Atomic writes**: All file operations use tempfile + os.replace
- **Git-tracked state**: `state/` directory is committed, providing audit trail
- **Phase 1 scope**: Single-ticker theses only (pair trades and options in Phase 2)

## Resources

- `references/thesis_lifecycle.md` — Status states and valid transitions
- `references/field_mapping.md` — Source skill → canonical field mapping
- `schemas/thesis.schema.json` — JSON Schema for thesis validation
- `../../examples/workflows/trade-memory-loop/sample-run-full-path/` — Worked end-to-end Plan → Trade → Record → Postmortem → Backtest → Journal example

## Concurrent writers, index validation, and recovery

All public thesis mutations and explicit `rebuild-index` use one advisory state-directory lock across read, fingerprint deduplication, validation and YAML/index writes. Threads and nested calls share the same lock; independent cooperating processes use POSIX flock or Windows byte-range locking. Directory aliases resolve to the same state path. Contention is bounded at 30 seconds and fails with an actionable error; wait for the other writer and retry. Leave the persistent `.lock` file in place: deleting or replacing it while writers run defeats coordination. The lock may create the directory/coordination file, but it does not repair business state implicitly.

Existing corrupt JSON, unsupported index structure or non-mapping index entries are rejected before ordinary mutation writes a thesis YAML. Preserve the state directory, stop writers and use the explicit `store ... rebuild-index` recovery command after examining `doctor` output. Missing indexes retain the historical YAML fingerprint fallback; rebuild explicitly to restore lookup completeness. Doctor and rebuild accept already-stored legacy equity shorts for historical review/recovery, preserving their index visibility; new equity-short registration and unsupported accounting mutations remain prohibited.

`doctor` takes the lock for existing writable directories to avoid observing a cooperating writer between its YAML and index replacements. It never creates a missing state directory; the CLI rejects a missing path. Read-only snapshots, including locations that reject coordination-file access, are inspected without taking a file lock or creating coordination metadata. Keep those snapshots stable during inspection. A busy writable lock and unrelated I/O failures still surface as errors. Individual files remain atomically replaced. This is local coordination among callers using this API, not a multi-file transaction or a crash/disk-failure rollback guarantee. Manual editors and other writers bypassing the API must not run concurrently; network/distributed filesystem lock behavior is outside this contract. After an interrupted save, inspect doctor and rebuild explicitly. No live account/API action is introduced.
