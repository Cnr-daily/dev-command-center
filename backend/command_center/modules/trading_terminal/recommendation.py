"""Hermes paper order recommendations for the trading desk.

The deterministic research result anchors the recommendation; Hermes writes
the operator-facing order proposal. This module never places an order: the
frontend applies a proposal to the ticket and the operator submits it through
the paper-only order route.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from . import decide as decision_module
from . import hermes_recommendation

MAX_RATIONALE = 1200
SYMBOL_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,15}$")
ORDER_TYPES = {"market", "limit", "stop"}
TIME_IN_FORCE = {"day", "gtc"}


def _utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _number(value, default=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def _blocked(message):
    return {
        "state": "blocked",
        "state_label": "Recommendation blocked",
        "message": message,
    }


def _invalid(message):
    return {
        "state": "invalid_request",
        "state_label": "Invalid input",
        "message": message,
    }


def _fallback(payload, research):
    analysis = research.get("analysis") or {}
    decision = research.get("decision") or {}
    action = str(decision.get("action") or analysis.get("action") or "NO_TRADE")
    symbol = str(payload.get("symbol") or "").strip().upper()
    if not symbol:
        pair = str(payload.get("pair") or "Y/X")
        symbol = pair.split("/")[0].strip().upper()
    side = str(payload.get("side") or "buy").strip().lower()
    if side not in {"buy", "sell"}:
        side = "buy"
    order_type = str(payload.get("order_type") or "market").strip().lower()
    if order_type not in ORDER_TYPES:
        order_type = "market"
    time_in_force = str(payload.get("time_in_force") or "day").strip().lower()
    if time_in_force not in TIME_IN_FORCE:
        time_in_force = "day"
    limit_price = _number(payload.get("limit_price"))
    stop_price = _number(payload.get("stop_price"))
    if order_type == "market":
        limit_price = None
        stop_price = None
    if action == "NO_TRADE":
        return {
            "state": "ready",
            "action": "NO_TRADE",
            "recommended_order": None,
            "rationale": "The deterministic research signal is NO_TRADE, so no paper order is recommended.",
            "risks": ["Research signal only; no order was placed."],
            "confidence": _number(decision.get("estimated_win_rate"), 0.5) or 0.5,
            "source": "deterministic",
            "paper_only": True,
            "created_at": _utc_now(),
        }
    order = {
        "symbol": symbol,
        "side": side,
        "qty": _number(payload.get("qty"), 1) or 1,
        "order_type": order_type,
        "limit_price": limit_price,
        "stop_price": stop_price,
        "time_in_force": time_in_force,
        "rationale": (
            f"Deterministic signal: {action} ({analysis.get('reason') or 'no reason'}). "
            "Hermes did not return a structured proposal; review the signal before applying."
        )[:MAX_RATIONALE],
        "risks": [
            "Research signal only; no order was placed.",
            "Human review is required before any paper submission.",
        ],
        "confidence": _number(decision.get("estimated_win_rate"), 0.5) or 0.5,
        "paper_only": True,
        "created_at": _utc_now(),
    }
    return {
        "state": "ready",
        "action": action,
        "recommended_order": order,
        "rationale": order["rationale"],
        "risks": order["risks"],
        "confidence": order["confidence"],
        "source": "deterministic",
        "paper_only": True,
        "created_at": _utc_now(),
    }


def _prompt(payload, research):
    analysis = research.get("analysis") or {}
    decision = research.get("decision") or {}
    symbol = str(payload.get("symbol") or "").strip().upper()
    pair = str(payload.get("pair") or "Y/X")
    side = str(payload.get("side") or "buy").lower()
    quantity = _number(payload.get("qty"), 1)
    order_type = str(payload.get("order_type") or "market").lower()
    limit_price = _number(payload.get("limit_price"))
    stop_price = _number(payload.get("stop_price"))
    time_in_force = str(payload.get("time_in_force") or "day").lower()
    if time_in_force not in TIME_IN_FORCE:
        time_in_force = "day"
    return f"""You are the operator's trading counterpart for a paper-only Alpaca console.
Do not place orders. Return one paper order recommendation for the operator's ticket.

Desk pair: {pair}
Research: action={analysis.get('action') or '—'} | reason={analysis.get('reason') or '—'} | hedge_ratio={analysis.get('hedge_ratio')} | adf_pvalue={analysis.get('adf_pvalue')} | hurst={analysis.get('hurst')} | z_score={analysis.get('z_score')} | window={analysis.get('window')}
Decision: action={decision.get('action') or '—'} | autonomy={decision.get('autonomy') or '—'} | estimated_win_rate={decision.get('estimated_win_rate')} | reward_risk_ratio={decision.get('reward_risk_ratio')} | timespan={decision.get('timespan') or '—'} | news_bias={decision.get('news_bias') or 'neutral'}

Ticket context: symbol={symbol} | side={side} | qty={quantity} | order_type={order_type} | limit_price={limit_price if limit_price is not None else 'null'} | stop_price={stop_price if stop_price is not None else 'null'} | time_in_force={time_in_force} | initial_investment={payload.get('initial_investment') or 1000}

Rules:
- The order must be for {symbol}, an orderable US equity/ETF. Do not suggest a different symbol.
- Paper only. No live orders, no option contracts, no crypto pairs.
- Choose side buy or sell, qty greater than zero, and order_type market, limit, or stop. If the type is limit or stop, include a positive price. Use day or gtc.
- Confidence between 0.5 and 0.95. Rationale no more than 100 words. Risks: one to four short strings.
- Base the recommendation on the research and decision above. Keep the operator's intended side unless the evidence clearly argues for the other side.
- Return ONLY a strict JSON object. No markdown, no prose, no code fence.
Schema:
{{"symbol": "{symbol}", "side": "buy", "qty": 1, "order_type": "market", "limit_price": null, "stop_price": null, "time_in_force": "day", "rationale": "...", "risks": ["..."], "confidence": 0.62, "paper_only": true}}"""


def recommend(payload):
    """Validate the desk context, run the deterministic research, and queue Hermes."""
    try:
        prices_y = payload.get("prices_y") or []
        prices_x = payload.get("prices_x") or []
        window = int(payload.get("window", 30))
        if not isinstance(prices_y, list) or not isinstance(prices_x, list):
            return _invalid("Provide prices_y and prices_x arrays.")
        if len(prices_y) != len(prices_x) or len(prices_y) < 20:
            return _invalid("Provide equal-length price arrays with at least 20 points.")
        if not 5 <= window <= 240:
            return _invalid("window must be between 5 and 240.")
        pair = str(payload.get("pair") or "Y/X")
        symbol = str(payload.get("symbol") or "").strip().upper()
        if not symbol:
            symbol = pair.split("/")[0].strip().upper()
        if not SYMBOL_RE.fullmatch(symbol):
            return _invalid("The ticket symbol must be an equity/ETF symbol such as AAPL.")
        research = decision_module.decide(
            {
                **payload,
                "pair": pair,
                "autonomous": False,
                "initial_investment": payload.get("initial_investment") or 1000,
            }
        )
        if research.get("state") != "ready":
            return _blocked(research.get("message") or research.get("state_label") or "The research decision is unavailable.")
        fallback = _fallback(payload, research)
        action = str((research.get("decision") or {}).get("action") or "NO_TRADE")
        if action == "NO_TRADE":
            return {"state": "ready", "recommendation": fallback}
        prompt = _prompt(payload, research)
        job_id = hermes_recommendation.start_recommendation(
            prompt,
            research,
            fallback,
            allowed_symbols={symbol},
        )
        return {"state": "queued", "job_id": job_id, "fallback": fallback}
    except (TypeError, ValueError) as error:
        return _invalid(str(error))
    except RuntimeError as error:
        return _blocked(str(error))
