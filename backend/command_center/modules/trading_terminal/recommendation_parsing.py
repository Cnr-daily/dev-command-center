"""Parsing and validation for Hermes paper order recommendations.

The model's reply is treated as untrusted text: the first JSON object is
extracted, then every order field is checked before it can be shown to an
operator or written into the paper ticket. Nothing here places an order.
"""

from __future__ import annotations

import json
import math
import re

MAX_CONFIDENCE = 0.95
MIN_CONFIDENCE = 0.5
MAX_QUANTITY = 1_000_000
MAX_RATIONALE = 1200
MAX_RISKS = 4
MAX_RISK_LENGTH = 300
ORDER_TYPES = {"market", "limit", "stop"}
TIME_IN_FORCE = {"day", "gtc"}
SYMBOL_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,15}$")


def _number(value, default=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def _risk_text(item):
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        for key in ("risk", "description", "text"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""


def normalise_order(raw, allowed_symbols=None):
    """Return a validated paper order, or raise ValueError."""
    if not isinstance(raw, dict):
        raise ValueError("Hermes did not return an order object.")
    if raw.get("paper_only") is False:
        raise ValueError("Hermes proposed a live order; paper-only is required.")
    symbol = str(raw.get("symbol") or "").strip().upper()
    if not SYMBOL_RE.fullmatch(symbol):
        raise ValueError("Hermes returned an invalid symbol.")
    if allowed_symbols and symbol not in {str(item).upper() for item in allowed_symbols}:
        raise ValueError("Hermes returned a symbol outside the desk.")
    side = str(raw.get("side") or "").strip().lower()
    if side not in {"buy", "sell"}:
        raise ValueError("Hermes returned an invalid side.")
    quantity = _number(raw.get("qty"))
    if quantity is None or quantity <= 0 or quantity > MAX_QUANTITY:
        raise ValueError("Hermes returned an invalid quantity.")
    order_type = str(raw.get("order_type") or "market").strip().lower()
    if order_type not in ORDER_TYPES:
        raise ValueError("Hermes returned an invalid order type.")
    limit_price = _number(raw.get("limit_price"))
    stop_price = _number(raw.get("stop_price"))
    if order_type == "limit" and limit_price is None:
        raise ValueError("Hermes omitted the limit price.")
    if order_type == "stop" and stop_price is None:
        raise ValueError("Hermes omitted the stop price.")
    if limit_price is not None and limit_price <= 0:
        raise ValueError("Hermes returned a non-positive limit price.")
    if stop_price is not None and stop_price <= 0:
        raise ValueError("Hermes returned a non-positive stop price.")
    if order_type == "market":
        limit_price = None
        stop_price = None
    time_in_force = str(raw.get("time_in_force") or "day").strip().lower()
    if time_in_force not in TIME_IN_FORCE:
        time_in_force = "day"
    confidence = _number(raw.get("confidence"), MIN_CONFIDENCE)
    confidence = min(MAX_CONFIDENCE, max(MIN_CONFIDENCE, confidence))
    rationale = str(raw.get("rationale") or "").strip()[:MAX_RATIONALE]
    if not rationale:
        raise ValueError("Hermes returned an empty rationale.")
    risks = []
    raw_risks = raw.get("risks")
    if isinstance(raw_risks, list):
        for item in raw_risks[:MAX_RISKS]:
            text = _risk_text(item)[:MAX_RISK_LENGTH]
            if text and text not in risks:
                risks.append(text)
    if not risks:
        risks = ["Research recommendation only; no order was placed."]
    return {
        "symbol": symbol,
        "side": side,
        "qty": quantity,
        "order_type": order_type,
        "limit_price": limit_price,
        "stop_price": stop_price,
        "time_in_force": time_in_force,
        "rationale": rationale,
        "risks": risks,
        "confidence": confidence,
        "paper_only": True,
    }


def parse_recommendation(reply, allowed_symbols=None):
    """Extract and validate the first JSON object in the model reply."""
    text = reply or ""
    start = text.find("{")
    if start < 0:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError:
        return None
    if not isinstance(value, dict):
        return None
    try:
        return normalise_order(value, allowed_symbols)
    except ValueError:
        return None
