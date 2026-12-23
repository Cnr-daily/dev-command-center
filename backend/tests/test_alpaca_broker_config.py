import tempfile
import unittest
from unittest import mock

from backend.command_center.modules.trading_terminal import alpaca_broker, config
from backend.tests.alpaca_support import _write_config


class NewBrokerConfigTests(unittest.TestCase):
    def test_new_broker_sections_are_resolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            loaded = config.load_config(str(trading))
            self.assertTrue(loaded["configured"])
            self.assertEqual(loaded["broker"], "alpaca")
            self.assertTrue(loaded["paper"])
            self.assertIn("crypto", loaded["asset_classes"])
            self.assertIn("alpaca", loaded["active_brokers"])
            self.assertIn("tradier", loaded["broker_sections"])
            choices = {choice["id"]: choice for choice in config.broker_choices(str(trading))}
            self.assertIn("alpaca", choices)
            self.assertIn("tradier", choices)
            self.assertNotIn("active", choices)
            self.assertTrue(choices["alpaca"]["active"])
            self.assertEqual(config.broker_credentials(str(trading)), ("test-key", "test-secret"))
            plugin = config.load_plugin_config(str(trading))
            self.assertTrue(plugin["enabled"])
            self.assertEqual(plugin["allowlist"], ["BTC/USDT", "ETH/USDT"])
            self.assertEqual(plugin["max_symbols"], 20)
            self.assertFalse(plugin["dry_run"])

    def test_dry_run_does_not_submit(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(
                tmp,
                plugin_text=(
                    "[plugins]\n"
                    "enabled = true\n"
                    "mode = paper\n"
                    "poll_interval_ms = 5000\n"
                    "max_symbols = 20\n"
                    "allowlist = BTC/USDT,ETH/USDT\n"
                    "log_level = info\n"
                    "dry_run = true\n"
                ),
            )
            with mock.patch.object(alpaca_broker, "_request_json") as request:
                result = alpaca_broker.place_order(
                    {"symbol": "BTC/USDT", "qty": 1, "side": "buy", "type": "market"},
                    str(trading),
                )
            request.assert_not_called()
            self.assertEqual(result["state"], "dry_run")


if __name__ == "__main__":
    unittest.main()
