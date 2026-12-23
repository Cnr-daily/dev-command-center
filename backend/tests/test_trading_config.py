import configparser
import os
import tempfile
import unittest
from pathlib import Path

from backend.command_center.modules.trading_terminal.config import load_config


class TradingConfigTests(unittest.TestCase):
    def test_missing_config_is_not_configured(self):
        result = load_config(Path("/tmp/definitely-missing-trading.conf"))
        self.assertFalse(result["configured"])
        self.assertFalse(result["exists"])

    def test_example_lists_every_api_service(self):
        example = Path(__file__).resolve().parents[1] / "trading" / "trading.conf.example"
        parser = configparser.ConfigParser()
        parser.read(example, encoding="utf-8")
        self.assertTrue(parser.has_section("services"))
        expected = {
            "alpaca",
            "interactive-brokers",
            "tradier",
            "oanda",
            "saxo-bank",
            "trade-station",
            "binance",
            "bybit",
            "okx",
            "kraken",
            "coinbase-advanced-trade",
            "deribit",
        }
        self.assertEqual(set(parser["services"]), expected)
        self.assertIn(parser["broker"]["name"].strip(), parser["services"])

    def test_services_section_does_not_change_broker_status(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trading.conf"
            path.write_text(
                "[broker]\nname = testbroker\npaper = true\nkey_id = id-123\nsecret_key = super-secret-value\n\n"
                "[services]\nalpaca = Alpaca | test\n",
                encoding="utf-8",
            )
            result = load_config(path)
            self.assertTrue(result["configured"])
            self.assertEqual(result["broker"], "testbroker")
            self.assertTrue(result["paper"])
            self.assertTrue(result["key_id_configured"])
            self.assertTrue(result["secret_configured"])
            self.assertNotIn("super-secret-value", str(result))
            self.assertNotIn("id-123", str(result))


if __name__ == "__main__":
    unittest.main()
