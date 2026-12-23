import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from backend.command_center.modules.squid_proxy.inspection import SquidInspector


class SquidInspectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "conf.d").mkdir()
        self.main = self.root / "squid.conf"
        self.main.write_text(
            "acl Safe_ports port 80 443\n"
            "http_access deny !Safe_ports\n"
            "acl localnet src 10.0.0.0/8\n"
            "http_access allow localnet\n"
            f"include {self.root}/conf.d/*.conf\n"
            "http_port 3128\n",
            encoding="utf-8",
        )
        (self.root / "conf.d" / "auth.conf").write_text(
            "auth_param basic program /usr/lib/squid/auth /etc/squid/passwords\n"
            "acl authenticated proxy_auth REQUIRED\n"
            "acl allowed_device src 192.0.2.44\n"
            "http_access allow authenticated\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_inspection_reports_status_listener_rules_and_redacts_values(self):
        def run(command, **_kwargs):
            if command[0] == "systemctl":
                output = "LoadState=loaded\nActiveState=active\nSubState=running\nMainPID=123\nCanReload=yes\n"
            elif command[0] == "squid":
                output = ""
            elif command[0] == "ss":
                output = "LISTEN 0 128 *:3128 *:*\n"
            elif command[0] == "ip":
                output = json.dumps([{"ifname": "wlan0", "flags": ["UP"], "addr_info": [{"family": "inet", "scope": "global", "local": "172.20.10.5"}]}])
            else:
                raise AssertionError(f"Unexpected command: {command}")
            return SimpleNamespace(returncode=0, stdout=output, stderr="")

        result = SquidInspector(self.main, command_runner=run).inspect()
        self.assertEqual(result["state"], "active")
        self.assertEqual(result["endpoint"]["port"], 3128)
        self.assertEqual(result["endpoint"]["callable_addresses"], ["172.20.10.5"])
        self.assertTrue(result["endpoint"]["wildcard_listener"])
        self.assertTrue(result["config"]["valid"])
        self.assertTrue(result["config"]["managed_include_supported"])
        self.assertIn("allow authenticated", result["config"]["access_rules"])
        self.assertIn("allowed_device", result["config"]["unused_acls"])
        rendered = json.dumps(result)
        self.assertNotIn("192.0.2.44", rendered)
        self.assertNotIn("/etc/squid/passwords", rendered)

    def test_external_conf_d_include_does_not_enable_filter_writes(self):
        self.main.write_text(
            f"include {self.root.parent / 'outside' / 'conf.d' / '*.conf'}\nhttp_port 3128\n",
            encoding="utf-8",
        )
        result = SquidInspector(
            self.main,
            command_runner=lambda command, **_kwargs: SimpleNamespace(
                returncode=0, stdout="", stderr=""
            ),
        ).inspect()
        self.assertFalse(result["config"]["managed_include_supported"])

    def test_missing_config_returns_a_safe_unavailable_state(self):
        result = SquidInspector(self.root / "missing.conf", command_runner=lambda *_a, **_k: SimpleNamespace(returncode=1, stdout="", stderr="hidden error")).inspect()
        self.assertEqual(result["config"]["state"], "unavailable")
        self.assertNotIn("hidden error", json.dumps(result))

    def test_inspection_reports_source_networks_and_recent_requests(self):
        log_path = self.root / "access.log"
        log_path.write_text(
            "1600000000.000 12 192.0.2.10 GET http://example.com/secure?token=secret HTTP/1.1 200 1234 TCP_MISS/200 NONE -/1.1\n"
            "1600000001.000 8 192.0.2.11 CONNECT example.com:443 HTTP/1.1 200 512 TCP_TUNNEL/200 NONE -/1.1\n",
            encoding="utf-8",
        )
        self.main.write_text(
            "acl Safe_ports port 80 443\n"
            "http_access deny !Safe_ports\n"
            "acl localnet src 10.0.0.0/8\n"
            "http_access allow localnet\n"
            f"access_log {log_path} squid\n"
            f"include {self.root}/conf.d/*.conf\n"
            "http_port 3128\n",
            encoding="utf-8",
        )

        def run(command, **_kwargs):
            if command[0] == "systemctl":
                return SimpleNamespace(returncode=0, stdout="ActiveState=active\nCanReload=yes\n", stderr="")
            if command[0] == "squid":
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            if command[0] == "ss":
                return SimpleNamespace(returncode=0, stdout="LISTEN 0 128 *:3128 *:*\\n", stderr="")
            if command[0] == "ip":
                return SimpleNamespace(returncode=0, stdout=json.dumps([{"flags": ["UP"], "addr_info": [{"family": "inet", "scope": "global", "local": "172.20.10.5"}]}]), stderr="")
            raise AssertionError(command)

        result = SquidInspector(self.main, command_runner=run, access_log_path=log_path).inspect()
        self.assertEqual(result["connections"]["source_networks"], ["10.0.0.0/8"])
        self.assertEqual(result["connections"]["recent_requests"][0]["destination"], "example.com")
        self.assertEqual(result["connections"]["recent_requests"][0]["path"], "/secure")
        self.assertEqual(result["connections"]["recent_requests"][1]["method"], "CONNECT")
        self.assertEqual(result["connections"]["recent_requests"][1]["destination"], "example.com:443")
        self.assertEqual(result["connections"]["outbound_destinations"], ["example.com"])
        self.assertNotIn("token=secret", json.dumps(result))

    def test_missing_access_log_is_reported_without_fabricating_requests(self):
        missing = self.root / "missing-access.log"
        result = SquidInspector(self.main, access_log_path=missing).inspect()
        self.assertFalse(result["connections"]["log_exists"])
        self.assertEqual(result["connections"]["recent_requests"], [])
        self.assertIn("unavailable", result["connections"]["log_status"].lower())

    def test_access_log_reader_returns_the_recent_window(self):
        log_path = self.root / "large-access.log"
        with log_path.open("w", encoding="utf-8") as stream:
            for index in range(600):
                stream.write(
                    f"1600000000.{index:03d} 1 192.0.2.10 GET http://example.com/{index} "
                    "HTTP/1.1 200 12 TCP_MISS/200 NONE -/1.1\n"
                )
        result = SquidInspector(self.main, access_log_path=log_path).inspect()
        self.assertEqual(result["connections"]["recent_requests"][-1]["path"], "/599")
        self.assertLessEqual(len(result["connections"]["recent_requests"]), 50)

    def test_inspection_parses_squid_native_log_format(self):
        log_path = self.root / "native-access.log"
        log_path.write_text(
            "1600000000.000    12 192.0.2.10 TCP_MISS/200 1234 GET "
            "http://example.com/secure?token=secret - -/- 1234\n"
            "1600000001.000     3 192.0.2.10 TCP_MISS/404 99 GET "
            "http://example.com/other - -/- 99\n",
            encoding="utf-8",
        )
        result = SquidInspector(self.main, access_log_path=log_path).inspect()
        entry = result["connections"]["recent_requests"][0]
        self.assertEqual(entry["client"], "192.0.2.10")
        self.assertEqual(entry["method"], "GET")
        self.assertEqual(entry["destination"], "example.com")
        self.assertEqual(entry["path"], "/secure")
        self.assertEqual(entry["status"], 200)
        self.assertEqual(entry["bytes"], 1234)
        self.assertEqual(
            result["connections"]["outbound_destination_counts"],
            [{"host": "example.com", "requests": 2}],
        )
        self.assertNotIn("token=secret", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
