"""Second-to-last paper decision with skill guards, news, and a local journal.

The decision is advisory. It never places an order and never reads a broker
account for trading. History is a one-line-per-decision JSONL journal, not a
transcript; credentials and full price arrays are not written to it.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from . import config as config_module
from . import news, skills
from .quant import analyze as analyze_series

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_HISTORY = PROJECT_ROOT / "trading-brain" / "history" / "decisions.jsonl"
_LOCK = threading.Lock()
TRADE_ACTIONS = {"LONG_SPREAD", "SHORT_SPREAD"}
NO_TRADE_ACTIONS = {"NO_TRADE", "HOLD", "EXIT"}


def _utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def history_path():
    return Path(os.getenv("TRADING_HISTORY", DEFAULT_HISTORY))


def _price_hash(prices_y, prices_x):
    payload = json.dumps([prices_y, prices_x], separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()[:24]


def _estimate(analysis, news_result, autonomous):
    action = analysis.get("action")
    z = abs(float(analysis.get("z_score") or 0))
    adf_ok = float(analysis.get("adf_pvalue") or 1) < 0.05
    hurst = float(analysis.get("hurst") or 0.5)
    mean_rev = hurst < 0.5
    bias = news_result.get("bias") if isinstance(news_result, dict) else "neutral"
    bias_score = {"bullish": 1, "bearish": -1, "neutral": 0}.get(bias, 0)
    confidence = 0.52 + min(0.12, z * 0.015) + (0.03 if adf_ok else 0) + (0.02 if mean_rev else 0) + (0.04 * bias_score)
    confidence = max(0.52, min(0.78, confidence))
    trade = action in TRADE_ACTIONS
    win_rate = round(confidence, 4) if trade else round(0.5 + (confidence - 0.5) * 0.5, 4)
    loss_rate = round(1 - win_rate, 4)
    reward_risk = 1.8 if trade and adf_ok else 1.0
    if action in NO_TRADE_ACTIONS:
        decision_action = "NO_TRADE"
        autonomy = "review"
    elif autonomous and win_rate >= 0.58 and reward_risk >= 1.5:
        decision_action = action
        autonomy = "paper_small"
    else:
        decision_action = action if trade else "NO_TRADE"
        autonomy = "review"
    return {
        "action": decision_action,
        "quant_action": action,
        "autonomy": autonomy,
        "estimated_win_rate": win_rate,
        "estimated_loss_rate": loss_rate,
        "estimated_win_percent": round(win_rate * 100, 1),
        "estimated_loss_percent": round(loss_rate * 100, 1),
        "reward_risk_ratio": reward_risk,
        "timespan": "intraday" if len(analysis.get("spread", [])) < 100 else "swing",
        "initial_investment": None,
        "reference_skill": "trading-trade-brain",
        "guard_skill": "trading-risk-audit",
        "authority": "second_to_last",
        "final_authority": "human_or_approved_execution_layer",
        "execution": "disabled_paper_research",
        "news_bias": bias,
        "news_confidence": news_result.get("confidence") if isinstance(news_result, dict) else "none",
        "news_horizon": (news_result.get("speculation") or {}).get("horizon") if isinstance(news_result, dict) else "unknown",
        "notes": [
            "Paper-only research decision; no order was placed.",
            "News is a headline heuristic, not a price forecast.",
            "Human approval or an approved execution layer remains final.",
        ],
    }


def _record(payload, analysis, decision, news_result, guards, broker, market, initial_investment):
    return {
        "pair": payload.get("pair") or "Y/X",
        "broker": broker,
        "market": market,
        "action": decision["action"],
        "autonomy": decision["autonomy"],
        "estimated_win_rate": decision["estimated_win_rate"],
        "estimated_loss_rate": decision["estimated_loss_rate"],
        "reward_risk_ratio": decision["reward_risk_ratio"],
        "timespan": decision["timespan"],
        "initial_investment": initial_investment,
        "reference_skill": decision["reference_skill"],
        "guard_skill": decision["guard_skill"],
        "skill_versions": {name: info["version"] for name, info in guards.get("skills", {}).items()},
        "guards": guards["state"],
        "news_sources": [
            source.get("source")
            for source in news_result.get("sources", [])
            if source.get("state") == "ok"
        ],
        "news_bias": news_result.get("bias"),
        "news_headlines": [
            item.get("title")
            for item in news_result.get("items", [])[:3]
            if item.get("title")
        ],
        "data_points": len(payload.get("prices_y") or []),
        "data_sha256": _price_hash(payload.get("prices_y") or [], payload.get("prices_x") or []),
        "metrics": {
            "hedge_ratio": analysis.get("hedge_ratio"),
            "adf_pvalue": analysis.get("adf_pvalue"),
            "hurst": analysis.get("hurst"),
            "z_score": analysis.get("z_score"),
        },
        "execution": "disabled_paper_research",
        "authority": "second_to_last",
        "final_authority": "human_or_approved_execution_layer",
    }


def _append(record, history_file=None):
    path = Path(history_file or history_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"ts": _utc_now(), **record}, sort_keys=True) + "\n")
        with path.open(encoding="utf-8") as handle:
            entries = sum(1 for _ in handle)
    return {"state": "written", "file": str(path), "entries": entries}


def _blocked_analysis(analysis, reason, guards=None, pair="Y/X"):
    guards = guards or {"state": "unknown", "skills": {}, "missing_skills": [], "missing_guards": []}
    record = {
        "pair": pair,
        "action": "NO_TRADE",
        "autonomy": "blocked",
        "reason": reason,
        "guards": guards["state"],
        "execution": "disabled_paper_research",
        "authority": "second_to_last",
    }
    try:
        history = _append(record)
    except Exception:
        history = {"state": "unavailable"}
    return {
        "state": "blocked",
        "state_label": "Blocked",
        "message": reason,
        "analysis": analysis,
        "guards": guards,
        "history": history,
    }


def decide(payload):
    """Run the quant analysis, guard check, news speculation, and log the paper decision."""
    try:
        prices_y = payload.get("prices_y") or []
        prices_x = payload.get("prices_x") or []
        window = int(payload.get("window", 30))
        pair = str(payload.get("pair") or "Y/X")
        analysis = analyze_series(prices_y, prices_x, window)
        analysis = {**analysis, "pair": pair}
        if analysis.get("state") != "ready":
            return _blocked_analysis(
                analysis,
                analysis.get("message") or "The analysis did not produce a ready signal.",
                pair=pair,
            )

        guards = skills.guard_status()
        if guards["state"] != "ok":
            return _blocked_analysis(
                analysis,
                "Required trading skills or guardrails are missing or incomplete.",
                guards,
                pair=pair,
            )

        news_result = payload.get("news")
        if news_result is None:
            news_result = news.fetch_news()
        elif news_result is False:
            news_result = {
                "state": "unavailable",
                "items": [],
                "sources": [],
                "bias": "neutral",
                "speculation": {
                    "bias": "neutral",
                    "horizon": "unknown",
                    "confidence": "none",
                    "caveat": "News was disabled by the caller.",
                },
                "note": "News disabled.",
            }

        decision = _estimate(analysis, news_result, bool(payload.get("autonomous")))
        decision = {**decision, "pair": pair}
        broker = payload.get("broker") or config_module.load_config().get("broker") or "alpaca"
        market = payload.get("market") or broker
        initial_investment = payload.get("initial_investment")
        if initial_investment is not None:
            try:
                initial_investment = float(initial_investment)
            except (TypeError, ValueError):
                initial_investment = None

        record = _record(
            payload,
            analysis,
            decision,
            news_result,
            guards,
            broker,
            market,
            initial_investment,
        )
        try:
            history = _append(record)
        except Exception as error:
            history = {"state": "unavailable", "error": type(error).__name__[:200]}

        return {
            "state": "ready",
            "state_label": "Paper decision ready",
            "analysis": analysis,
            "decision": decision,
            "news": news_result,
            "guards": guards,
            "pair": pair,
            "broker": broker,
            "market": market,
            "initial_investment": initial_investment,
            "history": history,
        }
    except Exception as error:
        return {
            "state": "error",
            "state_label": "Decision error",
            "message": str(error)[:300],
        }