import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.command_center.modules.trading_terminal import (
    alpaca,
    alpaca_broker,
    alpaca_candles,
    config as config_module,
    decide,
    mcp,
    news,
)


def cointegrated_pair(count=80, seed=3):
    import random

    rng = random.Random(seed)
    x = [0.0]
    spread = [0.0]
    for _ in range(1, count):
        x.append(x[-1] + rng.gauss(0.0, 1.0))
        spread.append(0.9 * spread[-1] + rng.gauss(0.0, 0.45))
    y = [1.7 * x[index] + spread[index] for index in range(count)]
    return y, x


class AlpacaConfigTests(unittest.TestCase):
    def _write_config(self, tmp, paper=True):
        path = Path(tmp) / "trading.conf"
        path.write_text(
            "[broker]\n"
            "name = Alpaca\n"
            f"paper = {'true' if paper else 'false'}\n"
            "key_id = test-key\n"
            "secret_key = test-secret\n",
            encoding="utf-8",
        )
        return path

    def test_readonly_check_uses_config_credentials_and_read_only_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_config(tmp)
            captured = []

            class Response:
                status = 200

                def read(self, limit=None):
                    return json.dumps(
                        {
                            "account_status": "ACTIVE",
                            "currency": "USD",
                            "portfolio_value": "1000",
                            "buying_power": "1000",
                        }
                    ).encode()

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

            def fake_urlopen(request, timeout=None):
                headers = {key.lower(): value for key, value in request.headers.items()}
                captured.append(
                    (
                        request.full_url,
                        headers.get("apca-api-key-id"),
                        headers.get("apca-api-secret-key"),
                    )
                )
                return Response()

            with mock.patch.object(alpaca.urllib.request, "urlopen", side_effect=fake_urlopen):
                result = alpaca.check_readonly(str(path))
            self.assertEqual(result["state"], "ok")
            self.assertEqual(len(captured), 1)
            url, key_id, secret = captured[0]
            self.assertEqual(url, "https://paper-api.alpaca.markets/v2/account")
            self.assertEqual(key_id, "test-key")
            self.assertEqual(secret, "test-secret")
            self.assertNotIn("/orders", url)
            self.assertNotIn("test-secret", json.dumps(result))

    def test_asset_list_maps_tradeable_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_config(tmp)
            captured = {}

            def fake_request(url, key_id, secret, method="GET", payload=None, max_bytes=None):
                captured["url"] = url
                captured["method"] = method
                captured["max_bytes"] = max_bytes
                return 200, [
                    {
                        "symbol": "AAPL",
                        "name": "Apple Inc.",
                        "exchange": "NASDAQ",
                        "status": "active",
                        "tradable": True,
                        "fractionable": True,
                        "shortable": False,
                        "marginable": True,
                        "easy_to_borrow": False,
                    },
                    {
                        "symbol": "MSFT",
                        "name": "Microsoft Corp.",
                        "exchange": "NASDAQ",
                        "status": "active",
                        "tradable": True,
                    },
                ]

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                body = alpaca_broker.list_assets(str(path), limit=10)
            self.assertEqual(body["state"], "ready")
            self.assertEqual(body["count"], 2)
            self.assertEqual([asset["symbol"] for asset in body["assets"]], ["AAPL", "MSFT"])
            self.assertIn("/v2/assets", captured["url"])
            self.assertEqual(captured["method"], "GET")
            self.assertEqual(captured["max_bytes"], alpaca_broker.MAX_ASSET_BYTES)

    def test_place_order_builds_and_submits_a_paper_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_config(tmp)
            captured = {}

            def fake_request(url, key_id, secret, method="GET", payload=None):
                captured["url"] = url
                captured["method"] = method
                captured["payload"] = payload
                return 201, {
                    "id": "order-1",
                    "symbol": "AAPL",
                    "qty": "2",
                    "side": "buy",
                    "type": "market",
                    "status": "accepted",
                }

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                body = alpaca_broker.place_order(
                    {"symbol": "aapl", "qty": 2, "side": "buy", "type": "market"},
                    str(path),
                )
            self.assertEqual(body["state"], "accepted")
            self.assertEqual(body["order"]["id"], "order-1")
            self.assertEqual(captured["method"], "POST")
            self.assertEqual(captured["url"], "https://paper-api.alpaca.markets/v2/orders")
            self.assertEqual(
                captured["payload"],
                {
                    "symbol": "AAPL",
                    "qty": "2",
                    "side": "buy",
                    "type": "market",
                    "time_in_force": "day",
                },
            )

    def test_candles_return_bars_from_alpaca(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_config(tmp)
            captured = {}

            def fake_request(url, key_id, secret, method="GET", payload=None):
                captured["url"] = url
                return 200, {
                    "data": [
                        {"t": "2026-12-20T00:00:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 3, "n": 4}
                    ]
                }

            with mock.patch.object(alpaca_candles, "_request_json", side_effect=fake_request):
                body = alpaca_candles.list_candles(
                    {"symbol": "aapl", "timeframe": "1Day", "limit": 5},
                    str(path),
                )
            self.assertEqual(body["state"], "ready")
            self.assertEqual(body["symbol"], "AAPL")
            self.assertEqual(body["count"], 1)
            self.assertEqual(body["candles"][0]["c"], 2)
            self.assertIn("/v2/stocks/AAPL/bars", captured["url"])
            self.assertIn("timeframe=1Day", captured["url"])

    def test_credentials_honor_trading_config_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trading.conf"
            path.write_text(
                "[broker]\nname = alpaca\nkey_id = test-key\nsecret_key = test-secret\npaper = true\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"TRADING_CONFIG": str(path)}):
                key_id, secret = alpaca._credentials(None)
        self.assertEqual(key_id, "test-key")
        self.assertEqual(secret, "test-secret")

    def test_missing_credentials_are_not_configured_without_a_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trading.conf"
            path.write_text("[other]\nvalue = 1\n", encoding="utf-8")
            with mock.patch.object(alpaca_broker, "_request_json") as request:
                body = alpaca_broker.list_assets(str(path), limit=10)
            self.assertEqual(body["state"], "not_configured")
            request.assert_not_called()

    def test_decision_uses_config_default_broker_and_market(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_config(tmp)
            history = Path(tmp) / "history.jsonl"
            old_history = os.environ.get("TRADING_HISTORY")
            old_path = config_module.DEFAULT_PATH
            os.environ["TRADING_HISTORY"] = str(history)
            config_module.DEFAULT_PATH = path
            try:
                with mock.patch.object(
                    news,
                    "fetch_news",
                    return_value={
                        "state": "ok",
                        "items": [],
                        "sources": [],
                        "bias": "neutral",
                        "score": 0,
                        "confidence": "low",
                        "speculation": {"bias": "neutral", "horizon": "next 1-5 sessions"},
                    },
                ):
                    body = decide.decide(
                        {
                            "prices_y": cointegrated_pair()[0],
                            "prices_x": cointegrated_pair()[1],
                            "window": 30,
                            "autonomous": True,
                            "initial_investment": 1000,
                        }
                    )
                self.assertEqual(body["broker"], "Alpaca")
                self.assertEqual(body["market"], "Alpaca")
            finally:
                config_module.DEFAULT_PATH = old_path
                if old_history is None:
                    os.environ.pop("TRADING_HISTORY", None)
                else:
                    os.environ["TRADING_HISTORY"] = old_history

    def test_mcp_tool_registry_exposes_read_only_alpaca(self):
        tool_names = {tool["name"] for tool in mcp.TOOLS}
        self.assertIn("trading.alpaca", tool_names)
        self.assertIn("trading.news", tool_names)
        self.assertIn("trading.decide", tool_names)


if __name__ == "__main__":
    unittest.main()