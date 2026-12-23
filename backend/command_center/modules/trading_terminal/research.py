"""Read-only pair discovery and deterministic stress scenarios.

These helpers are research-only. They never place orders, connect to a broker,
or present a paper signal as a prediction.
"""

import math

from .quant import analyze

MIN_POINTS = 20
MAX_POINTS = 5000
MAX_SERIES = 24
DEFAULT_SCENARIOS = ("level_shift_y", "scale_y", "lag_x", "noise_y")


def _finite(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must be numeric.") from error
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite.")
    return number


def _series_map(payload):
    raw = payload.get("series")
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, list):
        items = []
        for entry in raw:
            if not isinstance(entry, dict):
                raise ValueError("Each series must be an object with name and values.")
            name = entry.get("name")
            values = entry.get("values", entry.get("prices"))
            if not isinstance(name, str) or not isinstance(values, list):
                raise ValueError("Each series needs a name and a values array.")
            items.append((name, values))
    else:
        raise ValueError("Provide series as an object of name -> price array.")

    if not items:
        raise ValueError("Provide at least two named series.")
    if len(items) > MAX_SERIES:
        raise ValueError(f"At most {MAX_SERIES} series are allowed per request.")

    result = []
    for name, values in items:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Series names must be non-empty strings.")
        if not isinstance(values, list):
            raise ValueError(f"{name}: values must be an array.")
        if not MIN_POINTS <= len(values) <= MAX_POINTS:
            raise ValueError(f"{name}: provide between {MIN_POINTS} and {MAX_POINTS} points.")
        result.append((name.strip(), [_finite(value, f"{name}[{index}]") for index, value in enumerate(values)]))

    if len({len(values) for _, values in result}) != 1:
        raise ValueError("All series must have the same number of points.")
    return result


def _pair_arrays(payload):
    y = payload.get("prices_y")
    x = payload.get("prices_x")
    if not isinstance(y, list) or not isinstance(x, list):
        raise ValueError("Provide equal-length prices_y and prices_x arrays.")
    if not MIN_POINTS <= len(y) <= MAX_POINTS or len(y) != len(x):
        raise ValueError("prices_y and prices_x must be equal-length arrays with at least 20 points.")
    return (
        [_finite(value, f"prices_y[{index}]") for index, value in enumerate(y)],
        [_finite(value, f"prices_x[{index}]") for index, value in enumerate(x)],
    )


def _window(payload):
    try:
        window = int(payload.get("window", 30))
    except (TypeError, ValueError) as error:
        raise ValueError("window must be an integer.") from error
    if not 5 <= window <= 240:
        raise ValueError("window must be between 5 and 240.")
    return window


def _record(name_y, name_x, result, y, x):
    return {
        "pair": f"{name_y}/{name_x}",
        "asset_y": name_y,
        "asset_x": name_x,
        "hedge_ratio": result["hedge_ratio"],
        "adf_pvalue": result["adf_pvalue"],
        "hurst": result["hurst"],
        "z_score": result["z_score"],
        "action": result["action"],
        "reason": result["reason"],
        "eligible": result["adf_pvalue"] < 0.05 and result["hurst"] < 0.5,
        "prices_y": y,
        "prices_x": x,
    }


def discover_pairs(payload):
    """Rank every pair in a supplied universe by cointegration evidence."""
    window = _window(payload)
    limit = min(max(1, int(payload.get("limit", 10))), 50)
    series = _series_map(payload)
    pairs = []
    for index, (name_y, y) in enumerate(series):
        for name_x, x in series[index + 1:]:
            try:
                result = analyze(y, x, window=window)
            except ValueError:
                continue
            pairs.append(_record(name_y, name_x, result, y, x))
    pairs.sort(key=lambda item: (not item["eligible"], item["adf_pvalue"], item["hurst"]))
    return {
        "module": "trading_terminal",
        "state": "ready",
        "pairs": pairs[:limit],
        "window": window,
        "series_count": len(series),
        "eligible_count": sum(1 for item in pairs if item["eligible"]),
        "note": "Ranked by ADF p-value and Hurst regime. Multiple comparisons increase false-positive risk; treat this as research, not a trade recommendation.",
    }


def _summary(result):
    return {
        "hedge_ratio": result["hedge_ratio"],
        "adf_pvalue": result["adf_pvalue"],
        "hurst": result["hurst"],
        "z_score": result["z_score"],
        "action": result["action"],
        "reason": result["reason"],
        "eligible": result["adf_pvalue"] < 0.05 and result["hurst"] < 0.5,
    }


def _std(values):
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def _apply_scenario(name, y, x, payload):
    shock = float(payload.get("shock", 0.5))
    factor = float(payload.get("factor", 1.05))
    if not math.isfinite(shock) or not math.isfinite(factor):
        raise ValueError("shock and factor must be finite.")
    split = int(len(y) * 0.6)
    if name == "level_shift_y":
        amount = shock * _std(y)
        return [value + (amount if index >= split else 0.0) for index, value in enumerate(y)], x
    if name == "scale_y":
        return [value * (factor if index >= split else 1.0) for index, value in enumerate(y)], x
    if name == "lag_x":
        return y, [x[0]] + list(x[:-1])
    if name == "noise_y":
        amplitude = 0.05 * _std(y)
        return [
            value + amplitude * math.sin(2.0 * math.pi * index / max(2, len(y) // 4))
            for index, value in enumerate(y)
        ], x
    raise ValueError(f"Unknown stress scenario: {name}")


def stress_test(payload):
    """Run the base pair through deterministic structural, scaling, lag, and noise shocks."""
    y, x = _pair_arrays(payload)
    window = _window(payload)
    base = analyze(y, x, window=window)
    requested = payload.get("scenarios") or list(DEFAULT_SCENARIOS)
    if not isinstance(requested, list) or not requested:
        raise ValueError("scenarios must be a non-empty array of names.")
    scenarios = []
    for name in requested:
        if name not in DEFAULT_SCENARIOS:
            raise ValueError(f"Unknown stress scenario: {name}")
        shocked_y, shocked_x = _apply_scenario(name, y, x, payload)
        try:
            result = analyze(shocked_y, shocked_x, window=window)
        except ValueError as error:
            scenarios.append({"scenario": name, "state": "invalid_request", "message": str(error)})
            continue
        scenarios.append({"scenario": name, **_summary(result), "spread": result["spread"]})
    return {
        "module": "trading_terminal",
        "state": "ready",
        "base": _summary(base),
        "base_spread": base["spread"],
        "scenarios": scenarios,
        "note": "Deterministic research shocks only. This is not a cost-aware backtest and cannot predict live outcomes.",
    }