import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from backend.command_center.modules.trading_terminal.notice_bot import NoticeConfig, NoticeService, main
from backend.command_center.modules.trading_terminal.notice_core import utc_now, NoticeError
from backend.command_center.modules.trading_terminal.notice_platforms import build_adapter


class FakeAdapter:
    def __init__(self):
        self.posts = []
        self.events = []

    def post(self, notice):
        self.posts.append(notice)
        return {"id": f"msg-{notice.id}", "platform": "test"}

    def collect(self):
        return self.events.pop(0) if self.events else []


def entry(pair="AAPL/MSFT", action="SHORT_SPREAD", win=0.64, rr=1.8, ts=None, **overrides):
    item = {
        "pair": pair,
        "action": action,
        "broker": "alpaca",
        "authority": "second_to_last",
        "execution": "disabled_paper_research",
        "guards": "ok",
        "estimated_win_rate": win,
        "estimated_loss_rate": round(1 - win, 4),
        "reward_risk_ratio": rr,
        "initial_investment": 1000.0,
        "data_sha256": "data-1",
        "ts": ts or utc_now(),
        "metrics": {"adf_pvalue": 0.01, "hurst": 0.4, "z_score": 1.2},
        "market": "Alpaca paper",
    }
    item.update(overrides)
    return item


def config_for(journal, ledger, **overrides):
    values = {
        "enabled": True,
        "platform": "console",
        "dry_run": False,
        "min_win_rate": 0.60,
        "min_reward_risk": 1.8,
        "journal_path": journal,
        "ledger_path": ledger,
        "max_per_scan": 10,
    }
    values.update(overrides)
    return NoticeConfig(**values)


class NoticeBotTests(unittest.TestCase):
    def test_filters_thresholds_dedupes_and_records_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            journal = tmp_path / "decisions.jsonl"
            ledger = tmp_path / "ledger.jsonl"
            now = datetime.now(timezone.utc).replace(microsecond=0)
            first = entry(
                ts=(now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            )
            duplicate = entry(
                ts=(now - timedelta(hours=1, minutes=30)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
            )
            journal.write_text(
                "\n".join(
                    json.dumps(item)
                    for item in [
                        first,
                        duplicate,
                        entry(action="NO_TRADE", win=0.9, rr=3.0),
                        entry(win=0.55),
                        entry(execution="disabled_live"),
                        entry(broker="interactive-brokers"),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            adapter = FakeAdapter()
            service = NoticeService(config_for(journal, ledger), adapter, journal_path=journal, ledger_path=ledger)
            new = service.scan()
            self.assertEqual(len(new), 1)
            self.assertIn("APPROVE", new[0].message)
            self.assertEqual(len(adapter.posts), 1)
            self.assertEqual(service.scan(), [])
            self.assertIn('"status": "pending"', ledger.read_text(encoding="utf-8"))

            adapter.events = [[{"action": "approve", "code": new[0].id, "user_id": "456"}]]
            responded = service.poll()
            self.assertEqual(len(responded), 1)
            self.assertEqual(responded[0].status, "approved")
            self.assertEqual(responded[0].responded_by, "456")
            self.assertEqual(json.loads(ledger.read_text(encoding="utf-8").splitlines()[0])["status"], "approved")

    def test_dry_run_uses_console_without_discord_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            journal = tmp_path / "decisions.jsonl"
            ledger = tmp_path / "ledger.jsonl"
            journal.write_text(json.dumps(entry()) + "\n", encoding="utf-8")
            config = config_for(journal, ledger, platform="discord", dry_run=True)
            adapter = build_adapter(config)
            service = NoticeService(config, adapter, journal_path=journal, ledger_path=ledger)
            buffer = StringIO()
            with redirect_stdout(buffer):
                new = service.scan()
            self.assertEqual(len(new), 1)
            self.assertIn("PAPER TRADE NOTICE", buffer.getvalue())
            self.assertEqual(new[0].platform_message_id.startswith("console-"), True)

    def test_live_discord_requires_token_channel_and_owner(self):
        base = {
            "enabled": True,
            "platform": "discord",
            "dry_run": False,
            "journal_path": Path("unused"),
            "ledger_path": Path("unused"),
        }
        with self.assertRaises(NoticeError):
            build_adapter(NoticeConfig(**base))
        with self.assertRaises(NoticeError):
            build_adapter(NoticeConfig(**base, discord_bot_token="token", discord_channel_id="1"))
        with self.assertRaises(NoticeError):
            build_adapter(
                NoticeConfig(
                    **base,
                    discord_bot_token="token",
                    discord_channel_id="1",
                    discord_owner_ids=(),
                )
            )

    def test_cli_status_redacts_discord_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config = tmp_path / "trading.conf"
            config.write_text(
                "[notice]\n"
                "enabled = true\n"
                "platform = discord\n"
                "dry_run = false\n"
                "min_win_rate = 0.60\n"
                "min_reward_risk = 1.8\n"
                "discord_bot_token = super-secret-token\n"
                "discord_channel_id = 123\n"
                "discord_owner_ids = 456\n"
                "poll_seconds = 30\n"
                "lookback_hours = 24\n"
                "max_per_scan = 5\n"
                f"journal_path = {tmp_path / 'decisions.jsonl'}\n"
                f"ledger_path = {tmp_path / 'ledger.jsonl'}\n",
                encoding="utf-8",
            )
            output = __import__("io").StringIO()
            with redirect_stdout(output):
                code = main(["--config", str(config), "--status", "--json"])
            self.assertEqual(code, 0)
            text = output.getvalue()
            self.assertNotIn("super-secret-token", text)
            self.assertIn('"has_discord_token": true', text)
            self.assertIn('"discord_channel_id": "123"', text)

    def test_cli_dry_run_once_posts_to_console_and_records_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config = tmp_path / "trading.conf"
            journal = tmp_path / "decisions.jsonl"
            ledger = tmp_path / "ledger.jsonl"
            journal.write_text(json.dumps(entry()) + "\n", encoding="utf-8")
            config.write_text(
                "[notice]\n"
                "enabled = false\n"
                "platform = console\n"
                "dry_run = true\n"
                f"journal_path = {journal}\n"
                f"ledger_path = {ledger}\n",
                encoding="utf-8",
            )
            output = StringIO()
            with redirect_stdout(output):
                code = main(["--config", str(config), "--once", "--dry-run"])
            self.assertEqual(code, 0)
            text = output.getvalue()
            self.assertIn("PAPER TRADE NOTICE", text)
            self.assertIn('"new": 1', text)
            self.assertTrue(ledger.is_file())

    def test_cli_disabled_requires_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config = tmp_path / "trading.conf"
            config.write_text(
                "[notice]\nenabled = false\nplatform = console\ndry_run = false\n",
                encoding="utf-8",
            )
            output = StringIO()
            with redirect_stdout(output):
                code = main(["--config", str(config)])
            self.assertEqual(code, 2)
            self.assertIn("notice_bot_disabled", output.getvalue())


if __name__ == "__main__":
    unittest.main()