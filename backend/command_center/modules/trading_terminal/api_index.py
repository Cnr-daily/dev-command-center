"""Backend-owned index for the trading terminal's API calls and frontend hooks."""

from dataclasses import dataclass
from typing import Tuple

from .handler import (
    analyze as analyze_handler,
    alpaca_assets as alpaca_assets_handler,
    alpaca_candles as alpaca_candles_handler,
    chat_start,
    chat_status,
    discover as discover_handler,
    hermes_recommend as hermes_recommend_handler,
    hermes_recommend_status as hermes_recommend_status_handler,
    place_order as place_order_handler,
    status as status_handler,
    stress as stress_handler,
)


@dataclass(frozen=True, slots=True)
class TerminalApiSpec:
    key: str
    index: int
    handler: str
    hooks: Tuple[str, ...]
    purpose: str


TERMINAL_API_INDEX = {
    "status": TerminalApiSpec(
        "status",
        5001,
        "status",
        ("trading-console",),
        "Quant-lab status, redacted config, broker choices, MCP tool list, and readiness",
    ),
    "analyze": TerminalApiSpec(
        "analyze",
        5002,
        "analyze",
        ("desk-console",),
        "Analyze paired prices with OLS/ADF/Hurst/z-score/Kalman and a paper decision when requested",
    ),
    "discover": TerminalApiSpec(
        "discover",
        5003,
        "discover",
        ("research-console",),
        "Rank pairs in a supplied universe by cointegration evidence",
    ),
    "stress": TerminalApiSpec(
        "stress",
        5004,
        "stress",
        ("desk-console", "research-console"),
        "Run deterministic level/scale/lag/noise stress scenarios on one pair",
    ),
    "chat_start": TerminalApiSpec(
        "chat_start",
        5005,
        "chat_start",
        ("hermes-chat",),
        "Enqueue a background Hermes research job with optional desk context",
    ),
    "chat_status": TerminalApiSpec(
        "chat_status",
        5006,
        "chat_status",
        ("hermes-chat",),
        "Poll a background Hermes research job",
    ),
    "alpaca_assets": TerminalApiSpec(
        "alpaca_assets",
        5007,
        "alpaca_assets",
        ("desk-console",),
        "List tradeable US equities/ETFs from the configured Alpaca paper account, optional symbol filter",
    ),
    "place_order": TerminalApiSpec(
        "place_order",
        5008,
        "place_order",
        ("desk-console",),
        "Submit a validated paper-only order to the Alpaca paper account",
    ),
    "alpaca_candles": TerminalApiSpec(
        "alpaca_candles",
        5009,
        "alpaca_candles",
        ("desk-console",),
        "Fetch Alpaca stock or crypto candlesticks for a symbol and timeframe",
    ),
    "hermes_recommend": TerminalApiSpec(
        "hermes_recommend",
        5010,
        "hermes_recommend",
        ("desk-console",),
        "Queue a Hermes paper order recommendation for the current desk pair and ticket",
    ),
    "hermes_recommend_status": TerminalApiSpec(
        "hermes_recommend_status",
        5011,
        "hermes_recommend_status",
        ("desk-console",),
        "Poll a Hermes paper order recommendation job",
    ),
}

TERMINAL_HANDLERS = {
    "status": status_handler,
    "analyze": analyze_handler,
    "discover": discover_handler,
    "stress": stress_handler,
    "chat_start": chat_start,
    "chat_status": chat_status,
    "alpaca_assets": alpaca_assets_handler,
    "place_order": place_order_handler,
    "alpaca_candles": alpaca_candles_handler,
    "hermes_recommend": hermes_recommend_handler,
    "hermes_recommend_status": hermes_recommend_status_handler,
}

TERMINAL_ROUTE_SPECS = tuple(
    (spec.index, "trading_terminal", TERMINAL_HANDLERS[spec.handler], spec.hooks)
    for spec in TERMINAL_API_INDEX.values()
)