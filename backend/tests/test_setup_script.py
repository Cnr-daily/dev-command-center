import importlib.util
import stat
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("setup_api", ROOT / "scripts" / "setup-trading-api.py")
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


class SetupScriptTests(unittest.TestCase):
    def test_writer_600_and_market_choices(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trading.conf"
            setup._write_config(path, "alpaca", True, "TESTKEYID", "TESTSECRET")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            choices = setup.config_module.broker_choices(path)
            self.assertEqual(len(choices), 1)
            self.assertEqual(choices[0]["id"], "alpaca")
            self.assertEqual(choices[0]["name"], "Alpaca")
            self.assertTrue(choices[0]["paper"])
            loaded = setup.config_module.load_config(path)
            self.assertTrue(loaded["configured"])
            self.assertEqual(loaded["broker"], "alpaca")
            self.assertTrue(loaded["paper"])

    def test_writer_updates_active_alpaca_section_not_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trading.conf"
            path.write_text(
                "[brokers]\nactive = interactive-brokers\n\n"
                "[broker.interactive-brokers]\nenabled = true\npaper = true\n"
                "key_id = IBKEY\nsecret_key = IBSECRET\n\n"
                "[broker.alpaca]\nenabled = true\npaper = true\n"
                "asset_classes = us_equities\nprotocols = rest\n"
                "paper_rest_base_url = https://alpaca.markets\n"
                "data_base_url = https://alpaca.markets\n"
                "key_id = OLDKEY\nsecret_key = OLDSECRET\n\n"
                "[broker]\nname = alpaca\nkey_id = LEGACYKEY\nsecret_key = LEGACYSECRET\npaper = true\n",
                encoding="utf-8",
            )
            setup._write_config(path, "alpaca", True, "NEWKEY", "NEWSECRET")
            loaded = setup.config_module.load_config(path)
            self.assertEqual(loaded["active_brokers"][0], "alpaca")
            self.assertEqual(
                setup.config_module.broker_credentials(path, "alpaca"),
                ("NEWKEY", "NEWSECRET"),
            )
            self.assertEqual(
                setup.config_module.broker_credentials(path, "interactive-brokers"),
                ("IBKEY", "IBSECRET"),
            )
            section = setup.config_module.broker_section(path, "alpaca")
            self.assertEqual(section.get("paper_rest_base_url"), "https://paper-api.alpaca.markets")
            self.assertEqual(section.get("data_base_url"), "https://data.alpaca.markets")
            self.assertNotIn("[broker]\n", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()