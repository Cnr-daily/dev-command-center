"""Shared configuration, journal filtering, and ledger helpers for the notice bot."""

from __future__ import annotations

import configparser
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG = PROJECT_ROOT / "backend" / "trading" / "trading.conf"
DEFAULT_JOURNAL = PROJECT_ROOT / "trading-brain" / "history" / "decisions.jsonl"
DEFAULT_LEDGER = PROJECT_ROOT / "data" / "notice_ledger.jsonl"
TRADE_ACTIONS = {"LONG_SPREAD", "SHORT_SPREAD"}
APPROVAL_RE = re.compile(r"\b(APPROVE|REJECT)\s+([A-Za-z0-9_-]{4,})\b", re.IGNORECASE)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _resolve_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(item, dict):
                    entries.append(item)
    except OSError:
        return []
    return entries


def _write_jsonl(path: Path, entries: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for entry in entries:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
    temporary.replace(path)


class NoticeError(Exception):
    """A configuration or platform failure that should be shown, not guessed."""


@dataclass(frozen=True)
class NoticeConfig:
    enabled: bool = False
    platform: str = "console"
    dry_run: bool = True
    min_win_rate: float = 0.60
    min_reward_risk: float = 1.8
    discord_bot_token: str = ""
    discord_channel_id: str = ""
    discord_owner_ids: tuple[str, ...] = ()
    poll_seconds: int = 30
    lookback_hours: float = 24.0
    max_per_scan: int = 5
    journal_path: Path = DEFAULT_JOURNAL
    ledger_path: Path = DEFAULT_LEDGER

    @classmethod
    def load(cls, path: str | Path | None = None) -> "NoticeConfig":
        config_path = Path(path or os.getenv("TRADING_CONFIG", DEFAULT_CONFIG)).expanduser()
        parser = configparser.ConfigParser()
        try:
            parser.read(config_path, encoding="utf-8")
        except (OSError, configparser.Error):
            return cls()
        if not parser.has_section("notice"):
            return cls()
        section = parser["notice"]
        enabled = _bool(section.get("enabled"), False)
        dry_run = _bool(section.get("dry_run"), not enabled)
        platform = section.get("platform", "console").strip().lower() or "console"
        token = section.get("discord_bot_token", "").strip() or os.getenv("DISCORD_BOT_TOKEN", "")
        channel = section.get("discord_channel_id", "").strip()
        owners = tuple(
            item.strip()
            for item in section.get("discord_owner_ids", "").split(",")
            if item.strip()
        )
        return cls(
            enabled=enabled,
            platform=platform,
            dry_run=dry_run,
            min_win_rate=float(section.get("min_win_rate", "0.60")),
            min_reward_risk=float(section.get("min_reward_risk", "1.8")),
            discord_bot_token=token,
            discord_channel_id=channel,
            discord_owner_ids=owners,
            poll_seconds=max(1, int(section.get("poll_seconds", "30"))),
            lookback_hours=max(0.1, float(section.get("lookback_hours", "24"))),
            max_per_scan=max(1, int(section.get("max_per_scan", "5"))),
            journal_path=_resolve_path(section.get("journal_path", DEFAULT_JOURNAL)),
            ledger_path=_resolve_path(section.get("ledger_path", DEFAULT_LEDGER)),
        )

    def redacted(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "platform": self.platform,
            "dry_run": self.dry_run,
            "min_win_rate": self.min_win_rate,
            "min_reward_risk": self.min_reward_risk,
            "has_discord_token": bool(self.discord_bot_token),
            "discord_channel_id": self.discord_channel_id,
            "discord_owner_ids": list(self.discord_owner_ids),
            "poll_seconds": self.poll_seconds,
            "lookback_hours": self.lookback_hours,
            "max_per_scan": self.max_per_scan,
            "journal_path": str(self.journal_path),
            "ledger_path": str(self.ledger_path),
        }


def is_notice_worthy(entry: dict[str, Any], config: NoticeConfig, now: datetime | None = None) -> bool:
    if entry.get("execution") not in {"disabled_paper_research", "paper", "paper_research"}:
        return False
    if entry.get("broker") != "alpaca":
        return False
    if entry.get("authority") != "second_to_last":
        return False
    if entry.get("action") not in TRADE_ACTIONS:
        return False
    if str(entry.get("guards", "")).lower() not in {"ok", "passed"}:
        return False
    try:
        win_rate = float(entry.get("estimated_win_rate"))
        reward_risk = float(entry.get("reward_risk_ratio"))
    except (TypeError, ValueError):
        return False
    if win_rate < config.min_win_rate or reward_risk < config.min_reward_risk:
        return False
    timestamp = _parse_ts(entry.get("ts"))
    if timestamp is None:
        return False
    if now is None:
        now = datetime.now(timezone.utc)
    if timestamp < now - timedelta(hours=config.lookback_hours):
        return False
    return True


def notice_key(entry: dict[str, Any]) -> str:
    payload = json.dumps(
        {
            "pair": entry.get("pair"),
            "action": entry.get("action"),
            "data_sha256": entry.get("data_sha256"),
            "initial_investment": entry.get("initial_investment"),
            "estimated_win_rate": entry.get("estimated_win_rate"),
            "reward_risk_ratio": entry.get("reward_risk_ratio"),
            "metrics": entry.get("metrics") or {},
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def notice_id(key: str) -> str:
    return key[:10]