import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from backend.command_center.modules.squid_proxy.privileged_helper import apply_filter_transaction


class SquidPrivilegedHelperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config_root = self.root / "etc-squid"
        (self.config_root / "conf.d").mkdir(parents=True)
        self.config = self.config_root / "squid.conf"
        self.config.write_text(f"include {self.config_root}/conf.d/*.conf\nhttp_port 3128\n", encoding="utf-8")
        self.target = self.config_root / "conf.d" / "dev-command-center-filter.conf"
        self.backup = self.root / "backup" / "squid-filter.conf"

    def tearDown(self):
        self.temp.cleanup()

    def test_filter_write_is_atomic_validated_backed_up_and_reloaded(self):
        self.target.write_text("# previous filter\n", encoding="utf-8")
        calls = []

        def runner(command, **_kwargs):
            calls.append(command)
            if command[0].endswith("systemctl") and "show" in command:
                output = "ActiveState=active\nCanReload=yes\n"
            else:
                output = ""
            return SimpleNamespace(returncode=0, stdout=output, stderr="")

        result = apply_filter_transaction(["example.com"], self.config, self.target, self.backup, runner)
        self.assertTrue(result["ok"])
        self.assertTrue(result["reloaded"])
        self.assertIn("http_access deny dev_command_center_blocked_domains", self.target.read_text())
        self.assertEqual(self.backup.read_text(), "# previous filter\n")
        self.assertTrue(any(command[0].endswith("squid") and "parse" in command for command in calls))
        self.assertTrue(any(command[0].endswith("systemctl") and "reload" in command for command in calls))

    def test_invalid_squid_config_rolls_back_before_any_reload(self):
        self.target.write_text("# prior\n", encoding="utf-8")
        calls = []

        def runner(command, **_kwargs):
            calls.append(command)
            code = 1 if command[0].endswith("squid") else 0
            return SimpleNamespace(returncode=code, stdout="", stderr="private parser output")

        result = apply_filter_transaction(["example.com"], self.config, self.target, self.backup, runner)
        self.assertFalse(result["ok"])
        self.assertEqual(self.target.read_text(), "# prior\n")
        self.assertFalse(any("reload" in command for command in calls))
        self.assertNotIn("private parser output", str(result))

    def test_external_or_missing_managed_include_is_rejected(self):
        self.config.write_text("http_port 3128\n", encoding="utf-8")
        result = apply_filter_transaction(["example.com"], self.config, self.target, self.backup, lambda *_a, **_k: self.fail("must not run"))
        self.assertFalse(result["ok"])
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
