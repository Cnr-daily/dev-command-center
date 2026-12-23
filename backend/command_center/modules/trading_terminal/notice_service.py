"""Notice journal/ledger service: filter decisions, post notices, record approvals."""

from __future__ import annotations

import sys
import time
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .notice_core import (
    NoticeConfig,
    _read_jsonl,
    _write_jsonl,
    is_notice_worthy,
    notice_id,
    notice_key,
    utc_now,
)
from .notice_platforms import Notice, PlatformAdapter


def format_notice(entry: dict[str, Any], code: str) -> str:
    metrics = entry.get("metrics") or {}
    win = float(entry.get("estimated_win_rate") or 0)
    loss = float(entry.get("estimated_loss_rate") or 0)
    reward_risk = float(entry.get("reward_risk_ratio") or 0)
    try:
        adf = float(metrics.get("adf_pvalue"))
        hurst = float(metrics.get("hurst"))
        z_score = float(metrics.get("z_score"))
    except (TypeError, ValueError):
        adf = hurst = z_score = 0.0
    return (
        "PAPER TRADE NOTICE - Hermes second-to-last decision (threshold met)\n"
        f"Pair: {entry.get('pair', 'Y/X')}\n"
        f"Action: {entry.get('action')}\n"
        f"Est. win: {win:.1%} | Loss: {loss:.1%} | RR: {reward_risk:.2f} | "
        f"ADF: {adf:.4f} | Hurst: {hurst:.2f} | z: {z_score:+.2f}\n"
        f"Market: {entry.get('market', 'Alpaca paper')} | Execution: "
        f"{entry.get('execution', 'disabled_paper_research')}\n"
        f"Authority: {entry.get('authority', 'second_to_last')} (final: human)\n"
        f"Reply APPROVE {code} or REJECT {code} in Discord."
    )


def _looks_like_notice(entry: dict[str, Any]) -> bool:
    required = {"id", "key", "decision", "message", "status"}
    return required.issubset(entry)


class NoticeService:
    def __init__(
        self,
        config: NoticeConfig,
        adapter: PlatformAdapter,
        journal_path: str | Path | None = None,
        ledger_path: str | Path | None = None,
    ) -> None:
        self.config = config
        self.adapter = adapter
        self.journal_path = Path(journal_path or config.journal_path).expanduser()
        self.ledger_path = Path(ledger_path or config.ledger_path).expanduser()
        self.notices: list[Notice] = [
            Notice(**entry) for entry in _read_jsonl(self.ledger_path) if _looks_like_notice(entry)
        ]

    def _save(self) -> None:
        _write_jsonl(self.ledger_path, [asdict(notice) for notice in self.notices])

    def scan(self, now: datetime | None = None) -> list[Notice]:
        if now is None:
            now = datetime.now(timezone.utc)
        posted = {notice.key for notice in self.notices}
        fresh: list[Notice] = []
        for entry in _read_jsonl(self.journal_path):
            if not is_notice_worthy(entry, self.config, now):
                continue
            key = notice_key(entry)
            if key in posted:
                continue
            if len(fresh) >= self.config.max_per_scan:
                break
            code = notice_id(key)
            notice = Notice(
                id=code,
                key=key,
                decision=entry,
                message=format_notice(entry, code),
                created_at=utc_now(),
            )
            try:
                result = self.adapter.post(notice)
            except Exception as exc:
                print(f"notice post skipped: {exc}", file=sys.stderr)
                continue
            notice.platform_message_id = str(result.get("id", ""))
            self.notices.append(notice)
            posted.add(key)
            fresh.append(notice)
        self._save()
        return fresh

    def poll(self) -> list[Notice]:
        responded: list[Notice] = []
        for event in self.adapter.collect():
            code = str(event.get("code", ""))
            notice = next(
                (item for item in self.notices if item.id == code and item.status == "pending"),
                None,
            )
            if notice is None:
                continue
            action = str(event.get("action", "")).lower()
            if action in {"approve", "approved", "yes", "carry_out", "carry out"}:
                notice.status = "approved"
            elif action in {"reject", "rejected", "no", "stop"}:
                notice.status = "rejected"
            else:
                continue
            notice.responded_at = utc_now()
            notice.responded_by = str(event.get("user_id", ""))
            responded.append(notice)
        if responded:
            self._save()
        return responded

    def run_once(self) -> dict[str, Any]:
        new = self.scan()
        responded = self.poll()
        return {
            "new": [asdict(notice) for notice in new],
            "responded": [asdict(notice) for notice in responded],
            "ledger_entries": len(self.notices),
        }

    def run_forever(self) -> None:
        while True:
            try:
                result = self.run_once()
                if result["new"] or result["responded"]:
                    print(json.dumps(result, default=str), file=sys.stderr)
            except Exception as exc:
                print(f"notice bot error: {exc}", file=sys.stderr)
            time.sleep(max(1, self.config.poll_seconds))