import json
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from backend.command_center.api_engine.errors import ApiDispatchError
from backend.command_center.modules.squid_proxy import operations
from backend.command_center.modules.squid_proxy.operations import apply_filter, run_service_action


class SquidOperationTests(unittest.TestCase):
    def test_service_action_requires_exact_operator_confirmation(self):
        calls = []
        with self.assertRaises(ApiDispatchError) as raised:
            run_service_action("stop", "yes", runner=lambda *a, **k: calls.append(a))
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(calls, [])

    def test_service_action_uses_only_fixed_pkexec_systemctl_command(self):
        captured = {}

        def runner(command, **kwargs):
            captured.update(command=command, kwargs=kwargs)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        result = run_service_action("stop", "STOP SQUID", runner=runner, pkexec_path="/usr/bin/pkexec")
        self.assertEqual(captured["command"], ["/usr/bin/pkexec", "/usr/bin/systemctl", "stop", "squid.service"])
        self.assertFalse(captured["kwargs"].get("shell", False))
        self.assertEqual(result["action"], "stop")

    def test_filter_apply_requires_operator_confirmation_and_supported_include(self):
        calls = []
        with self.assertRaises(ApiDispatchError):
            apply_filter(["example.com"], "", True, runner=lambda *a, **k: calls.append(a))
        with self.assertRaises(ApiDispatchError):
            apply_filter(["example.com"], "APPLY SQUID FILTER", False, runner=lambda *a, **k: calls.append(a))
        self.assertEqual(calls, [])

    def test_filter_apply_uses_installed_root_owned_helper(self):
        with patch.object(operations, "SQUID_HELPER_PATH", Path("/nonexistent/dcc-missing-helper.py")):
            with self.assertRaises(ApiDispatchError) as raised:
                apply_filter(["example.com"], "APPLY SQUID FILTER", True, runner=lambda *a, **k: self.fail("must not run"))
        self.assertEqual(raised.exception.code, "admin_helper_unavailable")

    def test_filter_apply_sends_only_normalized_domains_to_fixed_helper(self):
        captured = {}

        def runner(command, **kwargs):
            captured.update(command=command, kwargs=kwargs)
            return SimpleNamespace(returncode=0, stdout=json.dumps({"ok": True, "domain_count": 1, "reloaded": True}), stderr="")

        result = apply_filter(
            ["Example.com"], "APPLY SQUID FILTER", True, runner=runner,
            pkexec_path="/usr/bin/pkexec", helper_path="/opt/dev-command-center/squid-helper.py",
        )
        self.assertEqual(captured["command"][:4], ["/usr/bin/pkexec", "/usr/bin/python3", "-I", "/opt/dev-command-center/squid-helper.py"])
        self.assertEqual(json.loads(captured["command"][5]), ["example.com"])
        self.assertEqual(result["domain_count"], 1)


if __name__ == "__main__":
    unittest.main()
