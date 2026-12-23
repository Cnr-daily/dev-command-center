#!/usr/bin/env python3
"""Check that the API engine can read the configured Alpaca paper keys.

Prints the config path, redacted key ID prefix/length, and the Alpaca paper
account HTTP result. Never prints the secret key. Exit 0 only when Alpaca
returns 200 for the paper account.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from backend.command_center.modules.trading_terminal import alpaca, config as config_module


def main() -> int:
    config = config_module.load_config()
    key_id, secret, error = alpaca._paper_credentials(None)
    if error:
        print(
            json.dumps(
                {
                    "ok": False,
                    "config_path": config.get("path"),
                    "broker": config.get("broker"),
                    "paper": config.get("paper"),
                    "error": error.get("note") or error.get("error"),
                    "key_id_prefix": None,
                    "secret_length": 0,
                },
                indent=2,
            )
        )
        return 2
    status, data = alpaca._request_json(f"{alpaca.PAPER_URL}/v2/account", key_id, secret)
    print(
        json.dumps(
            {
                "ok": status == 200,
                "config_path": config.get("path"),
                "broker": config.get("broker"),
                "paper": config.get("paper"),
                "key_id_prefix": (key_id[:4] + "...") if key_id else None,
                "key_id_length": len(key_id or ""),
                "secret_length": len(secret or ""),
                "account_http": status,
                "error": data.get("error") if isinstance(data, dict) else None,
            },
            indent=2,
        )
    )
    if key_id and not key_id.upper().startswith(("PK", "AK")):
        print(
            "note: key ID does not start with PK (paper) or AK (live); "
            "verify this is an Alpaca key for the selected environment."
        )
    return 0 if status == 200 else 2


if __name__ == "__main__":
    raise SystemExit(main())