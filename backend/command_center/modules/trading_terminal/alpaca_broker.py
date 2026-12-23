"""Alpaca orderable assets and paper-only order submission."""

from __future__ import annotations

import math
import urllib.parse

from . import asset_cache, config as config_module
from .alpaca import (
    MAX_ASSET_BYTES,
    MAX_ORDERS_PER_REQUEST,
    SYMBOL_PATTERN,
    TIME_IN_FORCE,
    _asset_summary,
    _failure,
    _order_summary,
    _paper_base_url,
    _paper_credentials,
    _request_json,
)


def _asset_classes(section):
    """Return the equity/ETF asset classes configured for the broker.

    Option contracts and crypto are excluded: the paper ticket is a stock
    console and option contracts are not share purchases.
    """
    mapping = {
        "us_equities": "us_equity",
        "us_equity": "us_equity",
        "etfs": "us_equity",
    }
    requested = config_module._split_list(section.get("asset_classes", ""))
    classes = []
    for item in requested:
        asset_class = mapping.get(item.lower())
        if asset_class and asset_class not in classes:
            classes.append(asset_class)
    return classes or ["us_equity"]


def _error_message(data, fallback="Alpaca request failed."):
    if isinstance(data, dict):
        return data.get("error") or data.get("message") or fallback
    if data:
        return str(data)[:500]
    return fallback


def list_assets(path=None, limit=250, query=None):
    """Return buyable assets from the active Alpaca paper broker.

    The list is limited by the requested page size, not by external-plugin
    settings. Options and crypto are excluded: this is the stock/ETF console,
    and option contracts are not share purchases. An optional symbol query
    filters the full catalogue.
    """
    key_id, secret, error = _paper_credentials(path)
    if error:
        return error
    plugin = config_module.load_plugin_config(path)
    section = config_module.broker_section(path, "alpaca") or {}
    asset_classes = _asset_classes(section)
    if not asset_classes:
        return _failure(
            "error",
            "No buyable asset classes are configured for Alpaca.",
            None,
            "No orders were placed.",
        )
    try:
        limit = max(1, min(int(limit), MAX_ORDERS_PER_REQUEST))
    except (TypeError, ValueError):
        limit = 250
    query = str(query or "").strip().upper()
    cache_key = str(path)
    cached = asset_cache.get(cache_key)
    last_error = None
    if cached is not None:
        assets = cached
    else:
        assets = []
        seen = set()
        for asset_class in asset_classes:
            # The assets endpoint returns the whole class in one page (about
            # 15 MB for US equities) and ignores a tradable filter, so the
            # read cap and the active/tradable filter both live here.
            query_string = urllib.parse.urlencode({"asset_class": asset_class})
            status, data = _request_json(
                f"{_paper_base_url(path)}/v2/assets?{query_string}",
                key_id,
                secret,
                max_bytes=MAX_ASSET_BYTES,
            )
            if status == 200 and isinstance(data, list):
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    if item.get("class") == "us_option":
                        continue
                    if not item.get("symbol") or not item.get("tradable") or item.get("status") != "active":
                        continue
                    summary = _asset_summary(item)
                    symbol = summary["symbol"]
                    if symbol in seen:
                        continue
                    seen.add(symbol)
                    assets.append(summary)
            elif status is not None:
                last_error = _failure(
                    "error",
                    _error_message(data),
                    status,
                    "No orders were placed.",
                )
        if assets or last_error is None:
            asset_cache.set(cache_key, assets)
    if not assets and last_error is not None:
        return last_error
    matched = (
        [asset for asset in assets if query in asset["symbol"].upper()]
        if query
        else list(assets)
    )
    matched.sort(key=lambda asset: asset["symbol"])
    selected = matched[:limit]
    result = {
        "state": "ready",
        "broker": "alpaca",
        "paper": True,
        "count": len(selected),
        "total": len(matched),
        "query": query,
        "truncated": len(matched) > limit,
        "assets": selected,
        "plugin": {
            "enabled": bool(plugin.get("enabled")),
            "allowlist": plugin.get("allowlist", []),
            "max_symbols": plugin.get("max_symbols"),
        },
        "note": "Active, tradable US equities/ETFs from the configured Alpaca paper broker; options and crypto are excluded.",
    }
    if query and not matched:
        result["message"] = f"No assets match {query!r}."
    return result


def place_order(payload, path=None):
    """Submit one order to the Alpaca paper endpoint, with validation."""
    if not isinstance(payload, dict):
        raise ValueError("Order payload must be an object.")
    key_id, secret, error = _paper_credentials(path)
    if error:
        return error
    plugin = config_module.load_plugin_config(path)
    try:
        symbol = str(payload.get("symbol", "")).strip().upper()
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise ValueError("Symbol must be a valid Alpaca symbol.")
        if plugin.get("enabled") and plugin.get("dry_run"):
            return {
                "state": "dry_run",
                "state_label": "Plugin dry run",
                "broker": "alpaca",
                "paper": True,
                "order": {
                    "symbol": symbol,
                    "side": str(payload.get("side", "")).lower(),
                    "qty": str(payload.get("qty", "")),
                },
                "note": "Plugin dry run; no order was submitted.",
            }
        try:
            quantity = float(payload.get("qty"))
        except (TypeError, ValueError) as exc:
            raise ValueError("Quantity must be numeric.") from exc
        if not math.isfinite(quantity) or quantity <= 0 or quantity > 1_000_000:
            raise ValueError("Quantity must be a positive number no greater than 1,000,000.")
        side = str(payload.get("side", "")).strip().lower()
        if side not in {"buy", "sell"}:
            raise ValueError("Side must be buy or sell.")
        order_type = str(payload.get("type", "market")).strip().lower()
        types = {"market": "market", "limit": "limit", "stop": "stop", "stop_limit": "stop_limit"}
        if order_type not in types:
            raise ValueError("Order type must be market, limit, stop, or stop_limit.")
        limit_raw = payload.get("limit_price")
        stop_raw = payload.get("stop_price")

        def price(value, required, label):
            if value in (None, ""):
                if required:
                    raise ValueError(f"{label} is required for this order type.")
                return None
            try:
                number = float(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{label} must be numeric.") from exc
            if not math.isfinite(number) or number <= 0:
                raise ValueError(f"{label} must be a positive number.")
            return format(number, "f")

        if order_type == "market":
            if limit_raw not in (None, "") or stop_raw not in (None, ""):
                raise ValueError("Market orders do not take a limit or stop price.")
            limit_price = stop_price = None
        elif order_type == "limit":
            limit_price = price(limit_raw, True, "Limit price")
            stop_price = None
        elif order_type == "stop":
            stop_price = price(stop_raw, True, "Stop price")
            limit_price = None
        else:
            limit_price = price(limit_raw, True, "Limit price")
            stop_price = price(stop_raw, True, "Stop price")

        time_in_force = str(payload.get("time_in_force", "day")).strip().lower()
        if time_in_force not in TIME_IN_FORCE:
            raise ValueError("Unsupported time-in-force value.")
        quantity_text = format(quantity, "f").rstrip("0").rstrip(".")
        body = {
            "symbol": symbol,
            "qty": quantity_text,
            "side": side,
            "type": types[order_type],
            "time_in_force": time_in_force,
        }
        if limit_price is not None:
            body["limit_price"] = limit_price
        if stop_price is not None:
            body["stop_price"] = stop_price

        status, data = _request_json(
            f"{_paper_base_url(path)}/v2/orders",
            key_id,
            secret,
            method="POST",
            payload=body,
        )
        if status in (200, 201) and isinstance(data, dict):
            return {
                "state": "accepted",
                "broker": "alpaca",
                "paper": True,
                "order": _order_summary(data),
                "note": "Paper order submitted to the Alpaca paper account.",
            }
        if status == 422:
            return _failure(
                "rejected",
                data.get("message") or data.get("error") or "Alpaca rejected the order.",
                status,
                "No live order was placed.",
            )
        if status in (401, 403):
            return _failure(
                "error",
                "Alpaca authentication failed; check the paper credentials.",
                status,
                "No orders were placed.",
            )
        if status is None:
            return _failure("error", data.get("error") or "Alpaca request failed.", None)
        return _failure(
            "error",
            data.get("message") or data.get("error") or "Alpaca order failed.",
            status,
        )
    except ValueError as error:
        return {
            "state": "invalid_request",
            "state_label": "Invalid order",
            "message": str(error),
            "broker": "alpaca",
            "paper": True,
            "note": "No orders were placed.",
        }