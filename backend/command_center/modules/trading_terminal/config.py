"""Read-only status for server-side trading credentials and plugin settings.

Supports the new layout with [brokers] active and [broker.<name>] sections,
while retaining the legacy single [broker] section. Secrets are never returned.
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[4]
CONFIG_DIR = PROJECT_ROOT / "backend" / "trading"
DEFAULT_PATH = CONFIG_DIR / "trading.conf"
DEFAULT_PLUGINS_PATH = CONFIG_DIR / "plugins.conf"
BROKER_PREFIX = "broker."
BROKER_LABELS = {
    "alpaca": "Alpaca",
    "interactive-brokers": "Interactive Brokers",
    "tradier": "Tradier",
    "oanda": "OANDA",
    "saxo-bank": "Saxo Bank",
    "trade-station": "Trade Station",
    "binance": "Binance",
    "bybit": "Bybit",
    "okx": "OKX",
    "kraken": "Kraken",
    "coinbase-advanced-trade": "Coinbase Advanced Trade",
    "deribit": "Deribit",
}


def _config_path(path=None):
    return Path(path or os.getenv("TRADING_CONFIG", DEFAULT_PATH)).expanduser()


def _read_parser(path=None):
    parser = configparser.ConfigParser()
    try:
        parser.read(_config_path(path), encoding="utf-8")
    except (OSError, configparser.Error):
        return None
    return parser


def _as_bool(value, default=False):
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on", "paper", "practice"}:
        return True
    if text in {"0", "false", "no", "off", "live"}:
        return False
    return default


def _as_int(value, default):
    try:
        return max(0, int(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _broker_names(parser):
    return [
        section[len(BROKER_PREFIX) :]
        for section in parser.sections()
        if section.startswith(BROKER_PREFIX) and len(section) > len(BROKER_PREFIX)
    ]


def _enabled(parser, section):
    return _as_bool(parser[section].get("enabled", "true"), True)


def _paper(section):
    value = section.get("paper", "")
    return _as_bool(value, False) if value else None


def _active_names(parser):
    names = []
    if parser.has_section("brokers") and parser.has_option("brokers", "active"):
        names = [item.strip() for item in parser.get("brokers", "active").split(",") if item.strip()]
    if not names and parser.has_section("broker"):
        name = parser["broker"].get("name", "").strip()
        if name:
            names = [name]
    if not names:
        names = [name for name in _broker_names(parser) if _enabled(parser, f"{BROKER_PREFIX}{name}")]
    return names


def _section_for(parser, broker=None):
    names = _active_names(parser)
    chosen = broker or (names[0] if names else None)
    if chosen:
        section_name = f"{BROKER_PREFIX}{chosen}"
        if parser.has_section(section_name):
            return chosen, dict(parser[section_name])
    if parser.has_section("broker"):
        legacy_name = parser["broker"].get("name", "").strip() or "broker"
        return legacy_name, dict(parser["broker"])
    return None, None


def _split_list(value):
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _note(section):
    assets = _split_list(section.get("asset_classes", ""))
    protocols = _split_list(section.get("protocols", ""))
    parts = []
    if assets:
        parts.append("assets: " + ", ".join(assets))
    if protocols:
        parts.append("protocols: " + ", ".join(protocols))
    return "; ".join(parts) or "enabled broker"


def load_config(path=None, broker=None):
    config_path = _config_path(path)
    result = {
        "path": str(config_path),
        "configured": False,
        "broker": None,
        "paper": None,
        "key_id_configured": False,
        "secret_configured": False,
        "exists": config_path.exists(),
        "active_brokers": [],
        "broker_sections": [],
        "asset_classes": [],
        "protocols": [],
        "paper_rest_base_url": None,
        "data_base_url": None,
        "ws_stream_url": None,
        "paper_ws_stream_url": None,
    }
    if not config_path.is_file():
        return result
    parser = _read_parser(path)
    if parser is None:
        result["error"] = "config_unreadable"
        return result
    result["active_brokers"] = _active_names(parser)
    result["broker_sections"] = _broker_names(parser)
    chosen, section = _section_for(parser, broker)
    if section is None:
        result["error"] = "missing_broker_section"
        return result
    key_id = section.get("key_id", "").strip()
    secret = section.get("secret_key", "").strip()
    result.update(
        {
            "configured": bool(key_id and secret),
            "broker": chosen,
            "paper": _paper(section),
            "key_id_configured": bool(key_id),
            "secret_configured": bool(secret),
            "asset_classes": _split_list(section.get("asset_classes", "")),
            "protocols": _split_list(section.get("protocols", "")),
            "paper_rest_base_url": section.get("paper_rest_base_url") or None,
            "data_base_url": section.get("data_base_url") or None,
            "ws_stream_url": section.get("ws_stream_url") or None,
            "paper_ws_stream_url": section.get("paper_ws_stream_url") or None,
        }
    )
    return result


def broker_section(path=None, broker=None):
    parser = _read_parser(path)
    if parser is None:
        return None
    _, section = _section_for(parser, broker)
    return section


def broker_credentials(path=None, broker=None):
    section = broker_section(path, broker)
    if not section:
        return None, None
    return section.get("key_id", "").strip(), section.get("secret_key", "").strip()


def broker_choices(path=None):
    """Return enabled broker sections, not the [brokers] active list itself."""
    config_path = _config_path(path)
    if not config_path.is_file():
        return []
    parser = _read_parser(path)
    if parser is None:
        return []
    services = {}
    if parser.has_section("services"):
        for key, value in parser["services"].items():
            services[key] = value.split("|")[0].strip()
    active = set(_active_names(parser))
    choices = []

    def add(name, paper, note="", active_flag=False):
        label = services.get(name) or BROKER_LABELS.get(name) or name.replace("-", " ").title()
        choices.append(
            {"id": name, "name": label, "paper": paper, "note": note, "active": active_flag}
        )

    for name in _broker_names(parser):
        section_name = f"{BROKER_PREFIX}{name}"
        if not _enabled(parser, section_name):
            continue
        add(name, _paper(parser[section_name]), _note(parser[section_name]), name in active)
    if parser.has_section("broker") and _enabled(parser, "broker"):
        name = parser["broker"].get("name", "").strip() or "broker"
        add(name, _paper(parser["broker"]), "active broker", name in active)
    # Legacy [brokers] table, excluding the new active list key.
    if not _broker_names(parser) and not parser.has_section("broker") and parser.has_section("brokers"):
        for name, value in parser["brokers"].items():
            if name == "active":
                continue
            parts = [part.strip() for part in value.split("|")]
            paper_text = parts[1].lower() if len(parts) > 1 else ""
            paper = None if paper_text in {"", "?"} else _as_bool(paper_text, False)
            add(name, paper, parts[2] if len(parts) > 2 else "", name in active)
    seen = set()
    unique = []
    for choice in choices:
        if choice["id"] in seen:
            continue
        seen.add(choice["id"])
        unique.append(choice)
    return unique


def load_plugin_config(path=None):
    if path:
        candidate = Path(path).expanduser().resolve().parent / "plugins.conf"
        if candidate.is_file():
            plugin_path = candidate
        else:
            return {
                "path": str(candidate),
                "enabled": False,
                "mode": "paper",
                "poll_interval_ms": 5000,
                "max_symbols": 20,
                "allowlist": [],
                "log_level": "info",
                "dry_run": True,
            }
    else:
        plugin_path = Path(
            os.getenv("TRADING_PLUGINS_CONFIG", DEFAULT_PLUGINS_PATH)
        ).expanduser()
    result = {
        "path": str(plugin_path),
        "enabled": False,
        "mode": "paper",
        "poll_interval_ms": 5000,
        "max_symbols": 20,
        "allowlist": [],
        "log_level": "info",
        "dry_run": True,
    }
    if not plugin_path.is_file():
        return result
    parser = configparser.ConfigParser()
    try:
        parser.read(plugin_path, encoding="utf-8")
    except (OSError, configparser.Error):
        return result
    if not parser.has_section("plugins"):
        return result
    section = parser["plugins"]
    result.update(
        {
            "enabled": _as_bool(section.get("enabled"), False),
            "mode": section.get("mode", "paper").strip().lower() or "paper",
            "poll_interval_ms": _as_int(section.get("poll_interval_ms"), 5000),
            "max_symbols": max(1, _as_int(section.get("max_symbols"), 20)),
            "allowlist": _split_list(section.get("allowlist", "")),
            "log_level": section.get("log_level", "info").strip().lower() or "info",
            "dry_run": _as_bool(section.get("dry_run"), True),
        }
    )
    return result