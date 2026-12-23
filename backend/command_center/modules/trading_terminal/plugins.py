"""Sanitized external-plugin configuration for backend/trading/plugins.conf."""

import configparser
import os
from pathlib import Path

from .config import CONFIG_DIR


PLUGIN_PATH = CONFIG_DIR / "plugins.conf"
PLUGIN_FIELDS = (
    {"key": "enabled", "label": "Enabled", "type": "bool", "default": False},
    {"key": "mode", "label": "Mode", "type": "select", "default": "paper",
     "options": ["paper", "live", "replay"]},
    {"key": "poll_interval_ms", "label": "Poll interval ms", "type": "int",
     "default": 5000, "minimum": 250, "maximum": 60000},
    {"key": "max_symbols", "label": "Max symbols", "type": "int",
     "default": 20, "minimum": 1, "maximum": 100},
    {"key": "allowlist", "label": "Allowlist", "type": "text",
     "default": "BTC/USDT,ETH/USDT", "max_length": 500},
    {"key": "log_level", "label": "Log level", "type": "select", "default": "info",
     "options": ["debug", "info", "warning", "error"]},
    {"key": "dry_run", "label": "Dry run", "type": "bool", "default": True},
)
ALLOWED_KEYS = {field["key"] for field in PLUGIN_FIELDS}


def _parse_bool(value, default=False):
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def _parse_int(value, field):
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field['label']} must be a whole number.")
    if number < field.get("minimum", 0) or number > field.get("maximum", 10 ** 6):
        raise ValueError(f"{field['label']} is outside the allowed range.")
    return number


def load_plugins(path=None):
    config_path = Path(path or os.getenv("PLUGINS_CONFIG", PLUGIN_PATH))
    result = {
        "path": str(config_path),
        "exists": config_path.exists(),
        "configured": False,
        "values": {field["key"]: field["default"] for field in PLUGIN_FIELDS},
        "fields": list(PLUGIN_FIELDS),
    }
    if not config_path.is_file():
        return result
    parser = configparser.ConfigParser()
    try:
        parser.read(config_path, encoding="utf-8")
    except (OSError, configparser.Error):
        result["error"] = "config_unreadable"
        return result
    if not parser.has_section("plugins"):
        result["error"] = "missing_plugins_section"
        return result
    section = parser["plugins"]
    for field in PLUGIN_FIELDS:
        key = field["key"]
        if key not in section:
            continue
        if field["type"] == "bool":
            result["values"][key] = _parse_bool(section.get(key))
        elif field["type"] == "int":
            try:
                result["values"][key] = _parse_int(section.get(key), field)
            except ValueError as error:
                result["error"] = str(error)
                return result
        else:
            result["values"][key] = section.get(key, field["default"]).strip()
    result["configured"] = any(
        result["values"][field["key"]] != field["default"] for field in PLUGIN_FIELDS
    )
    return result


def update_plugins(values, confirm=False):
    if not confirm:
        return {
            "module": "trading_terminal",
            "state": "confirmation_required",
            "message": "Confirm the plugin save before writing backend/trading/plugins.conf.",
        }
    if not isinstance(values, dict):
        return {"module": "trading_terminal", "state": "invalid_request", "message": "Values must be an object."}
    unknown = set(values) - ALLOWED_KEYS
    if unknown:
        return {
            "module": "trading_terminal",
            "state": "invalid_request",
            "message": f"Unknown plugin setting(s): {', '.join(sorted(unknown))}",
        }
    merged = load_plugins()["values"]
    try:
        for field in PLUGIN_FIELDS:
            key = field["key"]
            if key not in values:
                continue
            if field["type"] == "bool":
                merged[key] = _parse_bool(values[key], merged[key])
            elif field["type"] == "int":
                merged[key] = _parse_int(values[key], field)
            else:
                text = str(values[key]).strip()
                if len(text) > field.get("max_length", 500):
                    raise ValueError(f"{field['label']} is too long.")
                if field["type"] == "select" and text not in field.get("options", []):
                    raise ValueError(f"{field['label']} is not a valid option.")
                merged[key] = text
    except ValueError as error:
        return {"module": "trading_terminal", "state": "invalid_request", "message": str(error)}
    parser = configparser.ConfigParser()
    parser["plugins"] = {field["key"]: str(merged[field["key"]]).lower() if field["type"] == "bool" else str(merged[field["key"]]) for field in PLUGIN_FIELDS}
    try:
        config_path = PLUGIN_PATH
        config_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = config_path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            parser.write(handle)
        temporary.replace(config_path)
    except OSError:
        return {"module": "trading_terminal", "state": "write_unavailable", "message": "Could not write backend/trading/plugins.conf."}
    return {"module": "trading_terminal", "state": "saved", "plugins": load_plugins()}
