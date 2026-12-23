"""Trading quant-lab status and analysis with paper-only Alpaca assets/orders."""

from . import alpaca, alpaca_broker, alpaca_candles as alpaca_candles_module, config as config_module
from . import decide as decision_module
from . import hermes_bridge, hermes_recommendation, recommendation as recommendation_module, research
from . import sites
from .quant import analyze as analyze_series


def _invalid(message: str) -> dict:
    return {
        "module": "trading_terminal",
        "state": "invalid_request",
        "state_label": "Invalid input",
        "message": message,
    }


def _mcp_status():
    from .mcp import TOOLS

    return {
        "state": "available",
        "state_label": "Read-only tools",
        "command": ".venv/bin/python -m backend.command_center.modules.trading_terminal.mcp",
        "transport": "stdio",
        "tools": [tool["name"] for tool in TOOLS],
    }


def status(_payload: dict) -> dict:
    return {
        "module": "trading_terminal",
        "state": "quant_lab_ready",
        "state_label": "Quant lab ready",
        "market_data": "offline",
        "execution_enabled": False,
        "sites": sites.index()["sites"],
        "config": config_module.load_config(),
        "brokers": config_module.broker_choices(),
        "plugin": config_module.load_plugin_config(),
        "alpaca": {
            "state": "paper_ready",
            "state_label": "Paper trading ready",
            "note": "List orderable Alpaca paper assets and submit paper-only orders when paper credentials are configured. Live orders are blocked.",
        },
        "mcp": _mcp_status(),
    }


def analyze(payload: dict) -> dict:
    try:
        if payload.get("decision"):
            return decision_module.decide(payload)
        return analyze_series(
            payload.get("prices_y", []),
            payload.get("prices_x", []),
            window=int(payload.get("window", 30)),
            z_entry=float(payload.get("z_entry", 2.0)),
            z_exit=float(payload.get("z_exit", 0.0)),
        )
    except (TypeError, ValueError) as error:
        return {
            "module": "trading_terminal",
            "state": "invalid_request",
            "state_label": "Invalid input",
            "message": str(error),
        }


def discover(payload: dict) -> dict:
    try:
        return research.discover_pairs(payload)
    except (TypeError, ValueError) as error:
        return _invalid(str(error))


def stress(payload: dict) -> dict:
    try:
        return research.stress_test(payload)
    except (TypeError, ValueError) as error:
        return _invalid(str(error))


def chat_start(payload: dict) -> dict:
    try:
        job_id = hermes_bridge.start_job(
        payload.get("message", ""),
        payload.get("session_id"),
        payload.get("context"),
    )
    except ValueError as error:
        return _invalid(str(error))
    except RuntimeError as error:
        return {
            "module": "trading_terminal",
            "state": "busy",
            "state_label": "Research busy",
            "message": str(error),
        }
    return {
        "module": "trading_terminal",
        "state": "queued",
        "state_label": "Research queued",
        "job_id": job_id,
    }


def chat_status(payload: dict) -> dict:
    job = hermes_bridge.status(str(payload.get("job_id", "")))
    if job is None:
        return _invalid("Unknown research request.")
    return {"module": "trading_terminal", **job}


def hermes_recommend(payload: dict) -> dict:
    try:
        return recommendation_module.recommend(payload)
    except (TypeError, ValueError) as error:
        return _invalid(str(error))


def hermes_recommend_status(payload: dict) -> dict:
    job = hermes_recommendation.recommendation_status(str(payload.get("job_id", "")))
    if job is None:
        return _invalid("Unknown recommendation request.")
    return {"module": "trading_terminal", **job}


def alpaca_assets(payload: dict) -> dict:
    try:
        return alpaca_broker.list_assets(
            limit=int(payload.get("limit", 250)),
            query=payload.get("query"),
        )
    except (TypeError, ValueError) as error:
        return _invalid(str(error))


def place_order(payload: dict) -> dict:
    try:
        return alpaca_broker.place_order(payload)
    except (TypeError, ValueError) as error:
        return _invalid(str(error))


def alpaca_candles(payload: dict) -> dict:
    try:
        return alpaca_candles_module.list_candles(payload)
    except (TypeError, ValueError) as error:
        return _invalid(str(error))
