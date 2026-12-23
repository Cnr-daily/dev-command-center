#!/usr/bin/env python3
"""Configure backend/trading/trading.conf and run a read-only Alpaca check.

The wizard asks for the broker, key ID, secret, and paper/live choice. It
writes the ignored config with mode 600, preserves the [services] catalog,
and never prints key material. It writes the current broker.<name> section
and activates it, rather than the older legacy [broker] section. --check
verifies the active config without writing.
"""

from __future__ import annotations

import argparse
import configparser
import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.command_center.modules.trading_terminal import alpaca, config as config_module

EXAMPLE = ROOT / "backend" / "trading" / "trading.conf.example"
DEFAULT_CONFIG = ROOT / "backend" / "trading" / "trading.conf"


def _ask(prompt, default=""):
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or default


def _services():
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(EXAMPLE, encoding="utf-8")
    services = {}
    if parser.has_section("services"):
        for key, value in parser["services"].items():
            services[key] = value.split("|")[0].strip()
    return services


ALCAPA_DEFAULTS = {
    "enabled": "true",
    "paper": "true",
    "asset_classes": "us_equities, etfs, options, crypto",
    "protocols": "rest, websocket, sse",
    "rest_base_url": "https://alpaca.markets",
    "paper_rest_base_url": "https://paper-api.alpaca.markets",
    "data_base_url": "https://data.alpaca.markets",
    "ws_stream_url": "wss://stream.data.alpaca.markets/v2/iex",
    "paper_ws_stream_url": "wss://stream.data.sandbox.alpaca.markets/v2/iex",
}


def _credentials_are_real(path):
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(path, encoding="utf-8")
    for section_name in ("broker.alpaca", "broker"):
        if not parser.has_section(section_name):
            continue
        key_id = parser[section_name].get("key_id", "").strip()
        secret = parser[section_name].get("secret_key", "").strip()
        if key_id and secret and not alpaca._placeholder(key_id) and not alpaca._placeholder(secret):
            return True
    return False


def _write_config(path, broker_key, paper, key_id, secret):
    parser = configparser.ConfigParser(interpolation=None)
    if path.exists():
        parser.read(path, encoding="utf-8")
    else:
        parser.read(EXAMPLE, encoding="utf-8")
    section_name = f"broker.{broker_key}"
    if not parser.has_section(section_name):
        parser.add_section(section_name)
    if broker_key == "alpaca":
        for option, value in ALCAPA_DEFAULTS.items():
            if not parser[section_name].get(option):
                parser[section_name][option] = value
        parser[section_name]["paper_rest_base_url"] = "https://paper-api.alpaca.markets"
        parser[section_name]["data_base_url"] = "https://data.alpaca.markets"
    parser[section_name]["key_id"] = key_id
    parser[section_name]["secret_key"] = secret
    parser[section_name]["paper"] = "true" if paper else "false"
    if not parser.has_section("brokers"):
        parser.add_section("brokers")
    active = [item.strip() for item in parser.get("brokers", "active", fallback="").split(",") if item.strip()]
    if broker_key in active:
        active.remove(broker_key)
    active.insert(0, broker_key)
    parser.set("brokers", "active", ",".join(active))
    if parser.has_section("broker"):
        legacy_name = parser["broker"].get("name", "").strip() or "alpaca"
        if legacy_name == broker_key:
            parser.remove_section("broker")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        parser.write(handle)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return parser


def _print_choices(path):
    choices = config_module.broker_choices(path)
    print("Configured market choices for the terminal dropdown:")
    if not choices:
        print("  (none)")
    for choice in choices:
        paper = "paper" if choice.get("paper") else "live"
        print(f"  - {choice['id']} · {choice['name']} · {paper} · {choice.get('note', '')}".rstrip(" ·"))


def _print_report(result):
    print(f"Alpaca read-only check: {result.get('state_label') or result.get('state')}")
    print(f"Broker: {result.get('broker')} · {'paper' if result.get('paper') else 'live'}")
    if result.get("state") == "ok":
        print("HTTP 200 · account reachable. No orders were placed.")
        print("Balances are intentionally not printed here; use the app/Hermes tool if needed.")
    elif result.get("state") == "not_configured":
        print(result.get("note", "Not configured."))
    else:
        print(f"HTTP {result.get('http_status')}: {result.get('error', 'check failed')}")
    print("No orders were placed.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Run a read-only check on the active config.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="Config path (default: backend/trading/trading.conf).")
    parser.add_argument("--force", action="store_true", help="Prompt for new credentials even if a config exists.")
    args = parser.parse_args(argv)
    config_path = Path(args.config)

    if args.check:
        _print_choices(config_path)
        result = alpaca.check_readonly(config_path)
        _print_report(result)
        return 0 if result.get("state") == "ok" else 1

    print("Dev Command Center - Alpaca read-only setup")
    print("This wizard writes backend/trading/trading.conf with mode 600.")
    print("It never places orders and never prints key material.")
    print()

    services = _services()
    print("Broker catalog:")
    for index, (key, label) in enumerate(services.items(), start=1):
        print(f"  {index}. {label} ({key})")
    print("  1. Alpaca (read-only check wired)")
    print()

    choice = _ask("Choose a broker", "1")
    if choice != "1":
        print("Only Alpaca has a wired read-only adapter. Choose 1, or add an adapter for another broker first.")
        return 2
    broker_key = "alpaca"

    if _credentials_are_real(config_path) and not args.force:
        if _ask("Use the existing Alpaca credentials and run a read-only check?", "Y").lower() not in {"n", "no"}:
            _print_choices(config_path)
            _print_report(alpaca.check_readonly(config_path))
            return 0 if alpaca.check_readonly(config_path).get("state") == "ok" else 1

    key_id = getpass.getpass("Alpaca key ID (hidden): ").strip()
    secret = getpass.getpass("Alpaca secret key (hidden): ").strip()
    if not key_id or not secret:
        print("Both key ID and secret are required. No config was written.")
        return 2
    paper = _ask("Paper account? [Y/n]", "Y").lower() not in {"n", "no"}
    _write_config(config_path, broker_key, paper, key_id, secret)
    print(f"Wrote {config_path} with mode 600.")
    _print_choices(config_path)
    result = alpaca.check_readonly(config_path)
    _print_report(result)
    if result.get("state") != "ok":
        print("Troubleshooting: confirm the key/secret environment (paper vs live), DNS/network access,")
        print("and that the key is allowed for the paper or live account. Re-run with --check after fixes.")
        return 1
    print("Next: start the app and run a paper-only Hermes decision; execution remains disabled.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())