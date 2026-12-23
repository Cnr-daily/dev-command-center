"""Research index of broker and exchange APIs for algorithmic trading.

This is a starting point, not a recommendation. Verify current access, fees,
regional restrictions, and API terms before using any credential.
"""


SITES = [
    {
        "name": "Alpaca",
        "segment": "US equities, ETFs, options, crypto",
        "api": "REST, WebSocket, SSE",
        "paper": "Free paper environment",
        "best_for": "US equities and crypto automation with a modern API",
    },
    {
        "name": "Interactive Brokers",
        "segment": "Global multi-asset",
        "api": "TWS API, FIX, WebSocket",
        "paper": "Free paper account",
        "best_for": "Multi-asset systematic work that already uses IBKR",
    },
    {
        "name": "Tradier",
        "segment": "US equities and options",
        "api": "REST, WebSocket, SSE",
        "paper": "Sandbox environment",
        "best_for": "Options-focused US equity strategies",
    },
    {
        "name": "OANDA",
        "segment": "Forex and CFDs",
        "api": "REST, WebSocket",
        "paper": "Practice account",
        "best_for": "Forex and CFD systematic trading",
    },
    {
        "name": "Saxo Bank",
        "segment": "Global multi-asset",
        "api": "REST, WebSocket, FIX",
        "paper": "Demo account",
        "best_for": "European multi-asset automation",
    },
    {
        "name": "Trade Station",
        "segment": "US futures, equities, options",
        "api": "REST/WebSocket APIs",
        "paper": "Simulation environment",
        "best_for": "Futures and futures-oriented automation",
    },
    {
        "name": "Binance",
        "segment": "Crypto spot, futures, options",
        "api": "REST, WebSocket",
        "paper": "Testnet",
        "best_for": "Crypto systematic strategies where permitted",
    },
    {
        "name": "Bybit",
        "segment": "Crypto spot and derivatives",
        "api": "REST, WebSocket",
        "paper": "Demo environment",
        "best_for": "Crypto perp and options research",
    },
    {
        "name": "OKX",
        "segment": "Crypto and derivatives",
        "api": "REST, WebSocket",
        "paper": "Demo environment",
        "best_for": "Global crypto and derivatives experimentation",
    },
    {
        "name": "Kraken",
        "segment": "Crypto",
        "api": "REST, WebSocket",
        "paper": "Test/sandbox depending on product",
        "best_for": "US-friendly crypto automation",
    },
    {
        "name": "Coinbase Advanced Trade",
        "segment": "US crypto",
        "api": "REST, WebSocket",
        "paper": "Sandbox depending on product",
        "best_for": "US crypto automation",
    },
    {
        "name": "Deribit",
        "segment": "Crypto options and perpetuals",
        "api": "REST, WebSocket",
        "paper": "Testnet",
        "best_for": "Crypto options and derivative structure",
    },
]


def index():
    return {"module": "trading_terminal", "state": "ready", "sites": SITES}
