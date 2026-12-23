"""Minimal stdio MCP server for read-only trading research and quant tools."""

import json
import sys

from . import alpaca, config as config_module, decide as decide_module, news, research, sites
from .quant import analyze, dtw_distance


TOOLS = [
    {
        "name": "trading.quant",
        "description": "Analyze a paired price series with OLS hedging, ADF, Hurst, z-score, and Kalman hedge.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prices_y": {"type": "array", "items": {"type": "number"}},
                "prices_x": {"type": "array", "items": {"type": "number"}},
                "window": {"type": "integer", "default": 30},
            },
            "required": ["prices_y", "prices_x"],
        },
    },
    {
        "name": "trading.sites",
        "description": "Return the research index of broker and exchange APIs.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "trading.config",
        "description": "Return redacted trading.conf status without secret values.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "trading.dtw",
        "description": "Compute a normalized DTW distance between two numeric sequences.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sequence_a": {"type": "array", "items": {"type": "number"}},
                "sequence_b": {"type": "array", "items": {"type": "number"}},
            },
            "required": ["sequence_a", "sequence_b"],
        },
    },
    {
        "name": "trading.discover_pairs",
        "description": "Rank every pair in a supplied universe by cointegration evidence (ADF, Hurst, hedge ratio, z-score).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "series": {
                    "type": "object",
                    "description": "Map of asset name to a numeric price array. All arrays must be the same length.",
                    "additionalProperties": {"type": "array", "items": {"type": "number"}},
                },
                "window": {"type": "integer", "default": 30},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["series"],
        },
    },
    {
        "name": "trading.stress_test",
        "description": "Run a pair through deterministic level-shift, scaling, lag, and noise stress scenarios.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prices_y": {"type": "array", "items": {"type": "number"}},
                "prices_x": {"type": "array", "items": {"type": "number"}},
                "window": {"type": "integer", "default": 30},
                "scenarios": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["prices_y", "prices_x"],
        },
    },
    {
        "name": "trading.alpaca",
        "description": "Run a read-only Alpaca account check with the configured key ID/secret. Never places an order and never returns credentials.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "trading.news",
        "description": "Fetch recent ForexFactory and CNN Business headlines and summarize a conservative bullish/bearish keyword heuristic.",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 8, "minimum": 1, "maximum": 50}},
        },
    },
    {
        "name": "trading.decide",
        "description": "Second-to-last paper decision: quant analysis, skill/guard check, news speculation, estimated win/loss and reward-risk, then append a local decision journal. Advisory only; never executes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prices_y": {"type": "array", "items": {"type": "number"}},
                "prices_x": {"type": "array", "items": {"type": "number"}},
                "window": {"type": "integer", "default": 30},
                "z_entry": {"type": "number", "default": 2.0},
                "z_exit": {"type": "number", "default": 0.0},
                "broker": {"type": "string"},
                "market": {"type": "string"},
                "autonomous": {"type": "boolean", "default": False},
                "initial_investment": {"type": "number"},
            },
            "required": ["prices_y", "prices_x"],
        },
    },
]


def _result(id_value, result):
    return {"jsonrpc": "2.0", "id": id_value, "result": result}


def _error(id_value, code, message):
    return {"jsonrpc": "2.0", "id": id_value, "error": {"code": code, "message": message}}


def _call(name, arguments):
    if name == "trading.quant":
        return analyze(
            arguments.get("prices_y", []),
            arguments.get("prices_x", []),
            window=int(arguments.get("window", 30)),
        )
    if name == "trading.sites":
        return sites.index()
    if name == "trading.config":
        return config_module.load_config()
    if name == "trading.dtw":
        return {"distance": dtw_distance(arguments.get("sequence_a", []), arguments.get("sequence_b", []))}
    if name == "trading.discover_pairs":
        return research.discover_pairs(arguments)
    if name == "trading.stress_test":
        return research.stress_test(arguments)
    if name == "trading.alpaca":
        return alpaca.check_readonly()
    if name == "trading.news":
        return news.fetch_news(limit=int(arguments.get("limit", 8)))
    if name == "trading.decide":
        return decide_module.decide(arguments)
    raise ValueError(f"Unknown tool: {name}")


def handle_message(message):
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid request")
    method = message.get("method")
    id_value = message.get("id")
    if method == "initialize":
        return _result(id_value, {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "dev-command-center-trading", "version": "0.1.0"},
        })
    if method == "tools/list":
        return _result(id_value, {"tools": TOOLS})
    if method == "tools/call":
        name = (message.get("params") or {}).get("name")
        arguments = (message.get("params") or {}).get("arguments") or {}
        try:
            return _result(id_value, {"content": [{"type": "text", "text": json.dumps(_call(name, arguments))}]})
        except Exception as error:
            return _error(id_value, -32000, str(error))
    return _error(id_value, -32601, "Method not found")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        print(json.dumps(handle_message(message)), flush=True)


if __name__ == "__main__":
    main()
