"""Alpaca stock and crypto candle data for the paper trading terminal."""

from __future__ import annotations

import datetime as dt
import re
import urllib.parse

from .alpaca import _data_base_url, _paper_credentials, _request_json

SYMBOL_PATTERN = re.compile(r"^[A-Z][A-Z0-9./\\-]{0,31}$")
TIMEFRAMES = {"1Min", "5Min", "15Min", "1Hour", "1Day"}
RECENT_SIP_ERROR = "recent SIP data"


def _window(timeframe: str, limit: int, crypto: bool = False) -> tuple[str, str]:
    """Return a window that holds roughly the requested number of bars.

    The bars API returns the oldest rows first, so the window must not span
    more than ``limit`` bars or the newest candles would be dropped.
    """
    now = dt.datetime.now(dt.timezone.utc)
    if timeframe == "1Day":
        start = now - dt.timedelta(days=limit)
    elif timeframe == "1Hour":
        start = now - dt.timedelta(hours=limit)
    elif timeframe == "15Min":
        start = now - dt.timedelta(minutes=limit * (15 if crypto else 30))
    elif timeframe == "5Min":
        start = now - dt.timedelta(minutes=limit * (5 if crypto else 6))
    else:
        start = now - dt.timedelta(minutes=limit * (1 if crypto else 3))
    end = now
    return (
        start.isoformat().replace("+00:00", "Z"),
        end.isoformat().replace("+00:00", "Z"),
    )


def _stock_bars(data):
    """Read bars from either the v2 stocks envelope or a legacy data list."""
    if not isinstance(data, dict):
        return []
    bars = data.get("bars")
    if isinstance(bars, list):
        return bars
    if isinstance(data.get("data"), list):
        return data["data"]
    return []


def _crypto_bars(data, symbol):
    """Read the per-symbol map returned by the v1beta3 crypto bars endpoint."""
    if not isinstance(data, dict):
        return []
    bars = data.get("bars")
    if isinstance(bars, dict):
        if isinstance(bars.get(symbol), list):
            return bars[symbol]
        for value in bars.values():
            if isinstance(value, list):
                return value
    if isinstance(data.get("data"), list):
        return data["data"]
    return []


def _request_stock_bars(url, key_id, secret):
    """Request stock bars, falling back to IEX when recent SIP is blocked."""
    status, data = _request_json(url, key_id, secret)
    recent_sip = (
        status == 403
        and isinstance(data, dict)
        and RECENT_SIP_ERROR
        in str(data.get("message") or data.get("error") or "")
    )
    if recent_sip:
        separator = "&" if "?" in url else "?"
        status, data = _request_json(f"{url}{separator}feed=iex", key_id, secret)
    return status, data


def _error_message(data, fallback="Alpaca request failed."):
    if isinstance(data, dict):
        return data.get("error") or data.get("message") or fallback
    if data:
        return str(data)[:500]
    return fallback


def list_candles(payload, path=None):
    """Return Alpaca stock or crypto bars for a symbol, timeframe, and limit."""
    if not isinstance(payload, dict):
        raise ValueError("Candle payload must be an object.")
    key_id, secret, error = _paper_credentials(path)
    if error:
        return error
    symbol = str(payload.get("symbol", "")).strip().upper()
    if not SYMBOL_PATTERN.fullmatch(symbol):
        return {
            "state": "invalid_request",
            "state_label": "Invalid symbol",
            "message": "Symbol must be a valid Alpaca symbol.",
            "broker": "alpaca",
            "paper": True,
        }
    timeframe = str(payload.get("timeframe", "1Day")).strip()
    if timeframe not in TIMEFRAMES:
        return {
            "state": "invalid_request",
            "state_label": "Invalid timeframe",
            "message": "Timeframe must be 1Min, 5Min, 15Min, 1Hour, or 1Day.",
            "broker": "alpaca",
            "paper": True,
        }
    try:
        limit = max(1, min(int(payload.get("limit", 120)), 1000))
    except (TypeError, ValueError):
        limit = 120
    is_crypto = "/" in symbol
    start = payload.get("start") or _window(timeframe, limit, is_crypto)[0]
    end = payload.get("end") or _window(timeframe, limit, is_crypto)[1]
    data_url = _data_base_url(path)
    if is_crypto:
        query = urllib.parse.urlencode(
            {
                "symbols": symbol,
                "timeframe": timeframe,
                "start": start,
                "end": end,
                "limit": limit,
            }
        )
        status, data = _request_json(
            f"{data_url}/v1beta3/crypto/us/bars?{query}",
            key_id,
            secret,
        )
        bars = _crypto_bars(data, symbol)
    else:
        query = urllib.parse.urlencode(
            {
                "timeframe": timeframe,
                "start": start,
                "end": end,
                "limit": limit,
            }
        )
        url = f"{data_url}/v2/stocks/{urllib.parse.quote(symbol, safe='')}/bars?{query}"
        status, data = _request_stock_bars(url, key_id, secret)
        bars = _stock_bars(data)
    if status == 200 and bars:
        candles = [
            {
                "t": item.get("t"),
                "o": item.get("o"),
                "h": item.get("h"),
                "l": item.get("l"),
                "c": item.get("c"),
                "v": item.get("v"),
                "n": item.get("n"),
            }
            for item in bars
            if isinstance(item, dict)
        ]
        return {
            "state": "ready",
            "broker": "alpaca",
            "symbol": symbol,
            "timeframe": timeframe,
            "count": len(candles),
            "candles": candles,
            "note": "Alpaca crypto candles from the market data API."
            if "/" in symbol
            else "Alpaca stock candles from the market data API.",
        }
    if status == 200:
        return {
            "state": "empty",
            "state_label": "No candles",
            "broker": "alpaca",
            "paper": True,
            "symbol": symbol,
            "timeframe": timeframe,
            "count": 0,
            "candles": [],
            "message": f"No {timeframe} candles returned for {symbol} in the requested window.",
            "note": "Try a shorter window or a symbol with recent trades.",
        }
    if status in (401, 403):
        return {
            "state": "error",
            "broker": "alpaca",
            "paper": True,
            "http_status": status,
            "error": _error_message(
                data,
                "Alpaca authentication failed; check the paper credentials.",
            ),
            "note": "No orders were placed.",
        }
    if status is None:
        return {
            "state": "error",
            "broker": "alpaca",
            "paper": True,
            "error": _error_message(data),
            "note": "No orders were placed.",
        }
    return {
        "state": "error",
        "broker": "alpaca",
        "paper": True,
        "http_status": status,
        "error": _error_message(data),
        "note": "No orders were placed.",
    }
