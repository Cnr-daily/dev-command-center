"""CLI for the Hermes paper-notice / human-approval bot.

Default is disabled and dry-run. Enable the [notice] section with a Discord
bot token/channel/owner ID for live notices, or use --dry-run/--once to test
the console flow without posting anywhere.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace

from .notice_core import DEFAULT_CONFIG, NoticeConfig, _read_jsonl, _resolve_path
from .notice_platforms import build_adapter
from .notice_service import NoticeService


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Hermes paper-trade notice/approval bot")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--once", action="store_true", help="scan and poll once, then exit")
    parser.add_argument("--dry-run", action="store_true", help="use the console adapter and never post live")
    parser.add_argument("--platform", choices=("discord", "console"))
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    parser.add_argument("--status", action="store_true", help="print redacted configuration and exit")
    parser.add_argument("--journal", default=None)
    parser.add_argument("--ledger", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        config = NoticeConfig.load(args.config)
    except ValueError as exc:
        print(json.dumps({"error": f"invalid_config: {exc}"}))
        return 2
    if args.platform:
        config = replace(config, platform=args.platform)
    if args.dry_run:
        config = replace(config, dry_run=True)
    ledger_path = _resolve_path(args.ledger or config.ledger_path)
    journal_path = _resolve_path(args.journal or config.journal_path)

    if args.status:
        print(json.dumps({"config": config.redacted(), "ledger_entries": len(_read_jsonl(ledger_path))}, indent=2))
        return 0

    if not config.enabled and not args.dry_run and not args.once:
        print(
            json.dumps(
                {
                    "error": "notice_bot_disabled",
                    "message": "Set enabled = true in the [notice] section or use --dry-run/--once.",
                }
            )
        )
        return 2

    try:
        adapter = build_adapter(config)
        service = NoticeService(config, adapter, journal_path=journal_path, ledger_path=ledger_path)
        if args.once:
            result = service.run_once()
        else:
            if not config.enabled:
                print(json.dumps({"error": "notice_bot_disabled"}))
                return 2
            service.run_forever()
            return 0
        if args.json:
            print(json.dumps(result, indent=2, default=str))
        else:
            print(
                json.dumps(
                    {
                        "new": len(result["new"]),
                        "responded": len(result["responded"]),
                        "ledger_entries": result["ledger_entries"],
                    }
                )
            )
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())