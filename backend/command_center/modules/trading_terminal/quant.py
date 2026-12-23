"""Small quant-lab helpers for pairs analysis, Hurst, DTW, and Kalman hedging."""

import math

import numpy as np
from statsmodels.tsa.stattools import adfuller


def _arrays(prices_y, prices_x):
    y = np.asarray(prices_y, dtype=float)
    x = np.asarray(prices_x, dtype=float)
    if y.ndim != 1 or x.ndim != 1 or y.size != x.size or y.size < 20:
        raise ValueError("Provide two equal-length series with at least 20 points.")
    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(x)):
        raise ValueError("Prices must be finite numbers.")
    return y, x


def ols_hedge(prices_y, prices_x):
    y, x = _arrays(prices_y, prices_x)
    x_mean = float(x.mean())
    y_mean = float(y.mean())
    variance = float(np.sum((x - x_mean) ** 2))
    if variance == 0:
        raise ValueError("The independent series has no variance.")
    beta = float(np.sum((x - x_mean) * (y - y_mean)) / variance)
    alpha = y_mean - beta * x_mean
    return alpha, beta


def _rolling_z(spread, window):
    values = np.asarray(spread, dtype=float)
    z = np.full(values.shape, np.nan, dtype=float)
    for index in range(window - 1, len(values)):
        window_values = values[index - window + 1:index + 1]
        std = float(np.std(window_values, ddof=1))
        if std > 0:
            z[index] = (values[index] - float(np.mean(window_values))) / std
    return z


def calculate_hurst(values, max_lag=20):
    series = np.asarray(values, dtype=float)
    if series.size < 20:
        raise ValueError("Hurst needs at least 20 points.")
    lags = list(range(2, min(max_lag, series.size // 2) + 1))
    if len(lags) < 3:
        raise ValueError("Hurst needs a longer series.")
    tau = [float(np.std(np.subtract(series[lag:], series[:-lag]))) for lag in lags]
    if any(value <= 0 for value in tau):
        raise ValueError("Hurst could not be calculated from zero variance.")
    slope = np.polyfit(np.log(lags), np.log(tau), 1)[0]
    return float(slope)


def kalman_hedge(prices_y, prices_x, process_variance=1e-4, observation_variance=1e-2):
    y, x = _arrays(prices_y, prices_x)
    x_mean = float(x.mean())
    y_mean = float(y.mean())
    x_std = float(x.std())
    y_std = float(y.std())
    if x_std == 0 or y_std == 0:
        raise ValueError("Kalman hedging needs variance in both series.")
    normalized_x = (x - x_mean) / x_std
    normalized_y = (y - y_mean) / y_std
    beta = 1.0
    variance = 1.0
    for y_value, x_value in zip(normalized_y, normalized_x):
        variance += process_variance
        denominator = variance * x_value * x_value + observation_variance
        gain = variance * x_value * x_value / denominator
        beta += gain * (float(y_value) - beta * float(x_value))
        variance = (1.0 - gain * x_value * x_value) * variance
    return float(beta * y_std / x_std)


def dtw_distance(sequence_a, sequence_b):
    a = np.asarray(sequence_a, dtype=float)
    b = np.asarray(sequence_b, dtype=float)
    if a.ndim != 1 or b.ndim != 1 or a.size == 0 or b.size == 0:
        raise ValueError("DTW expects two non-empty one-dimensional sequences.")
    if not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("DTW inputs must be finite numbers.")
    distance = np.full((a.size, b.size), np.inf, dtype=float)
    distance[0, 0] = abs(float(a[0] - b[0]))
    for index in range(1, a.size):
        distance[index, 0] = distance[index - 1, 0] + abs(float(a[index] - b[0]))
    for index in range(1, b.size):
        distance[0, index] = distance[0, index - 1] + abs(float(a[0] - b[index]))
    for row in range(1, a.size):
        for column in range(1, b.size):
            cost = abs(float(a[row] - b[column]))
            distance[row, column] = cost + min(distance[row - 1, column], distance[row, column - 1], distance[row - 1, column - 1])
    return float(distance[-1, -1] / max(a.size, b.size))


def analyze(prices_y, prices_x, window=30, z_entry=2.0, z_exit=0.0):
    y, x = _arrays(prices_y, prices_x)
    alpha, beta = ols_hedge(y, x)
    spread = y - (alpha + beta * x)
    if spread.size < window + 5:
        raise ValueError("The series is too short for the requested z-score window.")
    adf_pvalue = float(adfuller(spread, autolag="AIC", result_object=False)[1])
    hurst = calculate_hurst(spread)
    z_scores = _rolling_z(spread, window)
    current_z = float(z_scores[-1])
    if not math.isfinite(current_z):
        raise ValueError("The current z-score is unavailable.")
    if adf_pvalue >= 0.05:
        action = "NO_TRADE"
        reason = "Spread is non-stationary by ADF."
    elif hurst >= 0.5:
        action = "NO_TRADE"
        reason = "Regime is trending or random by Hurst."
    elif abs(current_z) <= z_exit:
        action = "EXIT"
        reason = "Spread is near its mean."
    elif current_z > z_entry:
        action = "SHORT_SPREAD"
        reason = "Spread is rich; short Y and hedge X."
    elif current_z < -z_entry:
        action = "LONG_SPREAD"
        reason = "Spread is cheap; long Y and hedge X."
    else:
        action = "HOLD"
        reason = "Spread is inside the entry band."
    return {
        "state": "ready",
        "alpha": alpha,
        "hedge_ratio": beta,
        "kalman_hedge": kalman_hedge(y, x),
        "spread": [float(value) for value in spread],
        "adf_pvalue": adf_pvalue,
        "hurst": hurst,
        "z_score": current_z,
        "window": window,
        "action": action,
        "reason": reason,
    }



