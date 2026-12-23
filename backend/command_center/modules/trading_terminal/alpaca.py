"""Alpaca paper credential checks and request helpers.

Reads the ignored server-side config (backend/trading/trading.conf or
$TRADING_CONFIG) and blocks live orders. Credentials are never returned to
the browser or included in responses.
"""

from __future__ import annotations

import configparser
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import config as config_module

PAPER_URL = "https://paper-api.alpaca.markets"
LIVE_URL = "https://api.alpaca.markets"
TIMEOUT = 8
MAX_BYTES = 200_000
# The asset catalogue is a single large page (about 15 MB for US equities), so
# asset listing opts into a much larger read cap than order and candle calls.
MAX_ASSET_BYTES = 32_000_000
MAX_ORDERS_PER_REQUEST = 1000
PLACEHOLDERS = {
    "REPLACE_WITH_KEY_ID",
    "REPLACE_WITH_SECRET",
    "CHANGE_ME",
    "YOUR_KEY_ID",
    "YOUR_SECRET",
}
SYMBOL_PATTERN = re.compile(r"^[A-Z][A-Z0-9./\-]{0,31}$")
TIME_IN_FORCE = {"day", "gtc", "opg", "clos", "fok", "ioc"}


def _placeholder(value):
    return not value or value.strip().upper() in PLACEHOLDERS


def _request_json(url, key_id, secret, method="GET", payload=None, max_bytes=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    limit = MAX_BYTES if max_bytes is None else max(1, int(max_bytes))
    headers = {
        # Alpaca's REST API expects the APCA- prefix; the ALPACA- prefix is rejected.
        "APCA-API-KEY-ID": key_id,
        "APCA-API-SECRET-KEY": secret,
        "Accept": "application/json",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
        headers["Content-Length"] = str(len(data))
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read(limit + 1)
            if len(body) > limit:
                return None, {"error": "response_too_large"}
            return response.status, json.loads(body or b"{}")
    except urllib.error.HTTPError as error:
        detail = error.read(2000).decode("utf-8", "replace")
        try:
            parsed = json.loads(detail)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            return error.code, parsed
        return error.code, {"error": detail[:500]}
    except json.JSONDecodeError:
        return None, {"error": "invalid_json_response"}
    except Exception as error:  # network/DNS/TLS failures are reported, not secrets
        return None, {"error": f"{type(error).__name__}: {error}"[:500]}


def _request(url, key_id, secret):
    return _request_json(url, key_id, secret)


def _config_path(path=None):
    return Path(path or os.getenv("TRADING_CONFIG", config_module.DEFAULT_PATH)).expanduser()


def _credentials(path=None, broker=None):
    key_id, secret = config_module.broker_credentials(path, broker or "alpaca")
    return key_id, secret


def _is_paper_url(url):
    if not url:
        return False
    host = urllib.parse.urlparse(url).netloc.lower()
    return "paper-api.alpaca.markets" in host or "sandbox" in host or "paper" in host


def _paper_base_url(path=None):
    section = config_module.broker_section(path, "alpaca") or {}
    for key in ("paper_rest_base_url", "rest_base_url"):
        candidate = section.get(key)
        if _is_paper_url(candidate):
            return candidate
    return PAPER_URL


def _data_base_url(path=None):
    section = config_module.broker_section(path, "alpaca") or {}
    candidate = section.get("data_base_url")
    if candidate and ("data.alpaca.markets" in candidate.lower() or "sandbox" in candidate.lower()):
        return candidate
    return "https://data.alpaca.markets"


def _paper_credentials(path):
    config = config_module.load_config(path)
    if not config.get("configured"):
        return None, None, {
            "state": "not_configured",
            "broker": config.get("broker"),
            "paper": config.get("paper"),
            "note": "No active Alpaca paper key ID/secret is configured.",
        }
    key_id, secret = _credentials(path, "alpaca")
    if _placeholder(key_id) or _placeholder(secret):
        return None, None, {
            "state": "not_configured",
            "broker": "alpaca",
            "paper": True,
            "note": "The active broker section still contains placeholder credentials.",
        }
    if not config.get("paper"):
        return None, None, {
            "state": "blocked",
            "broker": "alpaca",
            "paper": False,
            "error": "Paper trading only. Set paper = true in trading.conf.",
            "note": "Live orders are blocked.",
        }
    return key_id, secret, None


def _failure(state, message, http_status=None, note="No orders were placed."):
    result = {
        "state": state,
        "broker": "alpaca",
        "paper": True,
        "error": str(message)[:500],
        "note": note,
    }
    if http_status is not None:
        result["http_status"] = http_status
    return result


def _asset_summary(item):
    return {
        "symbol": item.get("symbol"),
        "name": item.get("name"),
        "exchange": item.get("exchange"),
        "asset_class": item.get("class") or item.get("asset_class"),
        "status": item.get("status"),
        "tradable": bool(item.get("tradable")),
        "fractionable": bool(item.get("fractionable")),
        "shortable": bool(item.get("shortable")),
        "marginable": bool(item.get("marginable")),
        "easy_to_borrow": item.get("easy_to_borrow"),
    }


def _order_summary(item):
    return {
        "id": item.get("id"),
        "client_order_id": item.get("client_order_id"),
        "symbol": item.get("symbol"),
        "side": item.get("side"),
        "type": item.get("type"),
        "qty": item.get("qty"),
        "filled_qty": item.get("filled_qty"),
        "filled_avg_price": item.get("filled_avg_price"),
        "status": item.get("status"),
        "time_in_force": item.get("time_in_force"),
        "created_at": item.get("created_at"),
    }


def check_readonly(path=None):
    """Verify paper credentials against the Alpaca read-only account endpoint."""
    key_id, secret, error = _paper_credentials(path)
    if error:
        return error
    status, data = _request_json(f"{_paper_base_url(path)}/v2/account", key_id, secret)
    if status == 200 and isinstance(data, dict):
        return {
            "state": "ok",
            "broker": "alpaca",
            "paper": True,
            "account_status": data.get("account_status"),
            "currency": data.get("currency"),
            "portfolio_value": data.get("portfolio_value"),
            "buying_power": data.get("buying_power"),
            "note": "Read-only Alpaca account check.",
        }
    if status in (401, 403):
        return _failure("error", "Alpaca authentication failed; check the paper credentials.", status)
    if status is None:
        return _failure("error", data.get("error") or "Alpaca request failed.", None)
    return _failure(
        "error",
        data.get("message") or data.get("error") or "Alpaca account request failed.",
        status,
    )


