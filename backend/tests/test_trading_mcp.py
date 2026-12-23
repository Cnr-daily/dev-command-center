import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.command_center.modules.trading_terminal import alpaca, news
from backend.command_center.modules.trading_terminal.mcp import handle_message


def cointegrated_pair(count=200, seed=7):
    import random

    rng = random.Random(seed)
    x = [0.0]
    spread = [0.0]
    for _ in range(1, count):
        x.append(x[-1] + rng.gauss(0.0, 1.0))
        spread.append(0.90 * spread[-1] + rng.gauss(0.0, 0.45))
    y = [1.7 * x[index] + spread[index] for index in range(count)]
    return y, x


class TradingMCPTests(unittest.TestCase):
    def test_tools_list_and_quant_call(self):
        initialized = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(initialized["result"]["serverInfo"]["name"], "dev-command-center-trading")
        listed = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertNotIn("trading.sample", names)
        self.assertEqual(len(names), 9)
        self.assertIn("trading.discover_pairs", names)
        self.assertIn("trading.stress_test", names)
        self.assertIn("trading.alpaca", names)
        self.assertIn("trading.news", names)
        self.assertIn("trading.decide", names)
        y, x = cointegrated_pair()
        called = handle_message({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "trading.quant", "arguments": {"prices_y": y, "prices_x": x}},
        })
        result = json.loads(called["result"]["content"][0]["text"])
        self.assertEqual(result["state"], "ready")
        self.assertLess(result["adf_pvalue"], 0.05)

    def test_discovery_and_stress_tools(self):
        y, x = cointegrated_pair()
        discovered = handle_message({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "trading.discover_pairs", "arguments": {"series": {"Y": y, "X": x}, "limit": 5}},
        })
        pairs = json.loads(discovered["result"]["content"][0]["text"])["pairs"]
        self.assertEqual(len(pairs), 1)
        self.assertEqual({pairs[0]["asset_y"], pairs[0]["asset_x"]}, {"Y", "X"})

        stressed = handle_message({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "trading.stress_test", "arguments": {"prices_y": y, "prices_x": x}},
        })
        body = json.loads(stressed["result"]["content"][0]["text"])
        self.assertEqual(body["state"], "ready")
        self.assertEqual(len(body["scenarios"]), 4)

    def test_news_parsers(self):
        cnn = news._parse_cnn(
            "<rss><channel><item><title>Rally lifts</title><link>https://example.test/a</link>"
            "<pubDate>Mon, 01 Jan 2024 00:00:00 GMT</pubDate></item></channel></rss>"
        )
        self.assertEqual(cnn[0]["title"], "Rally lifts")
        forexfactory = news._parse_forexfactory(
            '<div class="calendar__event_title">CPI</div>'
        )
        self.assertEqual(forexfactory[0]["title"], "CPI")

    def test_alpaca_news_and_decide_tools(self):
        y, x = cointegrated_pair()
        fixed_news = {
            "state": "ok",
            "items": [{"title": "Rally lifts", "source": "CNN Business"}],
            "sources": [{"source": "CNN Business", "state": "ok", "items": 1}],
            "bias": "bullish",
            "score": 1,
            "confidence": "low",
            "speculation": {"bias": "bullish", "horizon": "next 1-5 sessions"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("TRADING_HISTORY")
            os.environ["TRADING_HISTORY"] = str(Path(tmp) / "decisions.jsonl")
            try:
                with mock.patch.object(alpaca, "check_readonly", return_value={"state": "ok", "note": "No orders were placed."}):
                    alpaca_call = handle_message({
                        "jsonrpc": "2.0",
                        "id": 6,
                        "method": "tools/call",
                        "params": {"name": "trading.alpaca", "arguments": {}},
                    })
                self.assertEqual(json.loads(alpaca_call["result"]["content"][0]["text"])["state"], "ok")

                with mock.patch.object(news, "fetch_news", return_value=fixed_news):
                    news_call = handle_message({
                        "jsonrpc": "2.0",
                        "id": 7,
                        "method": "tools/call",
                        "params": {"name": "trading.news", "arguments": {"limit": 4}},
                    })
                    decide_call = handle_message({
                        "jsonrpc": "2.0",
                        "id": 8,
                        "method": "tools/call",
                        "params": {
                            "name": "trading.decide",
                            "arguments": {
                                "prices_y": y,
                                "prices_x": x,
                                "window": 30,
                                "autonomous": True,
                                "initial_investment": 1000.0,
                                "broker": "alpaca",
                                "market": "Alpaca · paper",
                            },
                        },
                    })
                self.assertEqual(json.loads(news_call["result"]["content"][0]["text"])["bias"], "bullish")
                body = json.loads(decide_call["result"]["content"][0]["text"])
                self.assertEqual(body["state"], "ready")
                self.assertEqual(body["decision"]["authority"], "second_to_last")
                self.assertEqual(body["history"]["state"], "written")
                self.assertEqual(len(Path(os.environ["TRADING_HISTORY"]).read_text(encoding="utf-8").splitlines()), 1)
            finally:
                if old is None:
                    os.environ.pop("TRADING_HISTORY", None)
                else:
                    os.environ["TRADING_HISTORY"] = old


if __name__ == "__main__":
    unittest.main()
