import re
import unittest
from pathlib import Path

from backend.command_center.modules.registry import build_route_registry
from backend.command_center.modules.trading_terminal import api_index

ROOT = Path(__file__).resolve().parents[2]


class TerminalApiIndexTests(unittest.TestCase):
    def test_index_matches_registry(self):
        registry = build_route_registry()
        self.assertEqual(
            [spec.index for spec in api_index.TERMINAL_API_INDEX.values()],
            [5001, 5002, 5003, 5004, 5005, 5006, 5007, 5008, 5009, 5010, 5011],
        )
        for spec in api_index.TERMINAL_API_INDEX.values():
            with self.subTest(operation=spec.key):
                route = registry.get(spec.index)
                self.assertIsNotNone(route)
                self.assertEqual(route.source, "frontend")
                self.assertEqual(route.destination, "trading_terminal")
                self.assertTrue(callable(route.handler))
                self.assertTrue(spec.hooks)

    def test_frontend_client_matches_index(self):
        client = (ROOT / "frontend/assets/js/api/terminal.mjs").read_text(encoding="utf-8")
        for spec in api_index.TERMINAL_API_INDEX.values():
            with self.subTest(operation=spec.key):
                pattern = rf"(?<![A-Za-z0-9_]){re.escape(spec.key)}\s*:\s*{spec.index}\b"
                self.assertRegex(client, pattern)

    def test_readme_matches_index(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for spec in api_index.TERMINAL_API_INDEX.values():
            with self.subTest(operation=spec.key):
                self.assertIn(f"| `{spec.key}` | {spec.index} |", readme)
                for hook in spec.hooks:
                    self.assertIn(f"`{hook}`", readme)