# Data Schemas

## Explicit pair analysis (route 5002 / MCP trading.quant)

```json
{
  "prices_y": [120.1, 120.4],
  "prices_x": [100.0, 100.2],
  "window": 30,
  "z_entry": 2.0,
  "z_exit": 0.0
}
```

Both arrays must be equal length, numeric, finite, and at least 20 points. The response includes hedge ratio, ADF p-value, Hurst, z-score, action, reason, and spread.

## Pair discovery (route 5003 / MCP trading.discover_pairs)

```json
{
  "series": {
    "EURUSD": [1.1, 1.2],
    "GBPUSD": [0.8, 0.9]
  },
  "window": 30,
  "limit": 10
}
```

`series` is an object or a list of `{name, values}` objects. All arrays must be equal length, 20-5000 points, and finite. At most 24 series and 50 returned pairs. Each result includes the pair, direction, metrics, `eligible`, and the source arrays so the UI can load/refresh the candidate.

## Stress test (route 5004 / MCP trading.stress_test)

```json
{
  "prices_y": [120.1, 120.4],
  "prices_x": [100.0, 100.2],
  "window": 30,
  "scenarios": ["level_shift_y", "scale_y", "lag_x", "noise_y"],
  "shock": 0.5,
  "factor": 1.05
}
```

`scenarios` must be a non-empty subset of the four supported names. Unknown names are invalid. The response includes base metrics, `base_spread`, and one result per scenario. Shocks are deterministic; `shock` scales the Y level shift and `factor` scales Y after 60% of the sample.

## Hermes chat job (routes 5005 / 5006)

Start:

```json
{"message": "research this pair and summarize the risks"}
```

Response: `{"state": "queued", "job_id": "<hex>"}`.

Status:

```json
{"job_id": "<hex>"}
```

Response while running: `{"state": "running", "elapsed": 2.3}`. When ready: `{"state": "ready", "reply": "...", "model": "...", "reasoning": "ultra"}`. On failure: `{"state": "error", "error": "..."}`.

The worker uses the solar-mini-4-5 model, ultra reasoning, and the trading-brain skills. It returns the final reply only; it does not return prompts, transcripts, or secrets. The job queue is in memory and is lost on restart.

## MCP tools

- `trading.quant`: explicit pair analysis.
- `trading.discover_pairs`: ranked universe pairs with source arrays.
- `trading.stress_test`: base plus deterministic scenarios.
- `trading.dtw`: normalized sequence distance.
- `trading.sites`: API service catalog.
- `trading.config`: redacted config status.

All are read-only. None place orders or connect to a broker.