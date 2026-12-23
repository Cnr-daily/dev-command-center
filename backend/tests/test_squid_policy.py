import unittest

from backend.command_center.modules.squid_proxy.policy import (
    build_filter_include,
    normalize_domains,
    service_command,
)


class SquidPolicyTests(unittest.TestCase):
    def test_domain_rules_are_normalized_and_rendered_without_free_form_config(self):
        domains = normalize_domains(["Example.COM", ".sub.example.com", "example.com"])
        self.assertEqual(domains, ["example.com", "sub.example.com"])
        include = build_filter_include(domains)
        self.assertIn("acl dev_command_center_blocked_domains dstdomain .example.com .sub.example.com", include)
        self.assertIn("http_access deny dev_command_center_blocked_domains", include)
        self.assertNotIn("http_access allow", include)

    def test_domain_filter_rejects_urls_ips_wildcards_and_directives(self):
        for value in ("https://example.com", "127.0.0.1", "*.example.com", "good.com\nhttp_access allow all", "bad domain"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_domains([value])

    def test_empty_list_renders_a_non_permissive_managed_file(self):
        include = build_filter_include([])
        self.assertIn("Managed by Dev Command Center", include)
        self.assertNotIn("allow all", include)

    def test_service_commands_are_fixed_and_allowlisted(self):
        self.assertEqual(service_command("start"), ["systemctl", "start", "squid.service"])
        self.assertEqual(service_command("stop"), ["systemctl", "stop", "squid.service"])
        self.assertEqual(service_command("reload"), ["systemctl", "reload", "squid.service"])
        self.assertEqual(service_command("pause"), ["systemctl", "kill", "--signal=STOP", "squid.service"])
        self.assertEqual(service_command("resume"), ["systemctl", "kill", "--signal=CONT", "squid.service"])
        with self.assertRaises(ValueError):
            service_command("shell https://example.invalid")


if __name__ == "__main__":
    unittest.main()
