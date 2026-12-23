"""Shared fixtures for the Alpaca broker and paper-route tests."""

from pathlib import Path

ALPACA_ASSET = {
    "symbol": "AAPL",
    "name": "Apple Inc.",
    "exchange": "XNAS",
    "asset_class": "us_equity",
    "tradable": True,
    "status": "active",
}
OPTION_ASSET = {
    "symbol": "AAPL 260116C00150000",
    "name": "Apple Inc. Option",
    "exchange": "XOPT",
    "class": "us_option",
    "tradable": True,
    "status": "active",
}
INACTIVE_ASSET = {
    "symbol": "OFFL",
    "name": "Off Liquidity",
    "exchange": "NYSE",
    "class": "us_equity",
    "tradable": False,
    "status": "inactive",
}
BAR = {"t": 1, "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 10, "n": 1}


def _write_config(root, plugin_text=None):
    trading = Path(root) / "trading.conf"
    trading.write_text(
        "[brokers]\n"
        "active = alpaca, tradier\n\n"
        "[broker.alpaca]\n"
        "enabled = true\n"
        "paper = true\n"
        "asset_classes = us_equities, etfs, options, crypto\n"
        "protocols = rest\n"
        "key_id = test-key\n"
        "secret_key = test-secret\n"
        "paper_rest_base_url = https://alpaca.markets\n"
        "data_base_url = https://alpaca.markets\n"
        "rest_base_url = https://alpaca.markets\n\n"
        "[broker.tradier]\n"
        "enabled = true\n"
        "paper = true\n"
        "key_id = tradier-key\n"
        "secret_key = tradier-secret\n",
        encoding="utf-8",
    )
    if plugin_text is None:
        plugin_text = (
            "[plugins]\n"
            "enabled = true\n"
            "mode = paper\n"
            "poll_interval_ms = 5000\n"
            "max_symbols = 20\n"
            "allowlist = BTC/USDT,ETH/USDT\n"
            "log_level = info\n"
            "dry_run = false\n"
        )
    (Path(root) / "plugins.conf").write_text(plugin_text, encoding="utf-8")
    return trading
