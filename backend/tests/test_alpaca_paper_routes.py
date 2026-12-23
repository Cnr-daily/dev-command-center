import tempfile
import unittest
from unittest import mock

from backend.command_center.modules.trading_terminal import alpaca_broker, alpaca_candles, asset_cache
from backend.tests.alpaca_support import (
    ALPACA_ASSET,
    BAR,
    INACTIVE_ASSET,
    OPTION_ASSET,
    _write_config,
)


class AlpacaPaperRouteTests(unittest.TestCase):
    def test_assets_use_paper_endpoint_and_include_non_allowlisted_equities(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            calls = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                calls.append((path, kwargs))
                if "/v2/assets" in path and "asset_class=us_equity" in path:
                    return 200, [ALPACA_ASSET, OPTION_ASSET, INACTIVE_ASSET]
                return 500, {"error": "unexpected"}

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                result = alpaca_broker.list_assets(str(trading), limit=250)
            self.assertEqual(result["state"], "ready")
            self.assertEqual([asset["symbol"] for asset in result["assets"]], ["AAPL"])
            self.assertEqual(result["count"], 1)
            self.assertEqual(result["total"], 1)
            self.assertFalse(result["truncated"])
            self.assertTrue(all(asset["asset_class"] == "us_equity" for asset in result["assets"]))
            # The plugin allowlist only contains BTC/USDT and ETH/USDT, so AAPL
            # being present proves the broker list is no longer gated by it.
            self.assertEqual(result["plugin"]["allowlist"], ["BTC/USDT", "ETH/USDT"])
            asset_calls = [call for call in calls if "/v2/assets" in call[0]]
            self.assertEqual(len(asset_calls), 1)
            for path, kwargs in asset_calls:
                self.assertIn("paper-api.alpaca.markets", path)
                self.assertEqual(kwargs.get("max_bytes"), alpaca_broker.MAX_ASSET_BYTES)
                self.assertNotIn("tradable=true", path)

    def test_assets_report_total_and_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            large = [
                {
                    "symbol": f"STOCK{index:04d}",
                    "name": f"Stock {index}",
                    "exchange": "NYSE",
                    "class": "us_equity",
                    "status": "active",
                    "tradable": True,
                    "fractionable": True,
                    "shortable": False,
                    "marginable": True,
                    "easy_to_borrow": True,
                }
                for index in range(4000)
            ]

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                if "/v2/assets" in path and "asset_class=us_equity" in path:
                    return 200, large
                if "/v2/assets" in path:
                    return 200, []
                return 500, {"error": "unexpected"}

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                result = alpaca_broker.list_assets(str(trading), limit=100)
            self.assertEqual(result["state"], "ready")
            self.assertEqual(result["total"], 4000)
            self.assertEqual(result["count"], 100)
            self.assertTrue(result["truncated"])
            self.assertEqual(len(result["assets"]), 100)

    def test_assets_filter_by_symbol_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            msft = {**ALPACA_ASSET, "symbol": "MSFT", "name": "Microsoft Corp."}
            tsla = {**ALPACA_ASSET, "symbol": "TSLA", "name": "Tesla Inc."}

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                if "/v2/assets" in path and "asset_class=us_equity" in path:
                    return 200, [ALPACA_ASSET, msft, tsla, OPTION_ASSET, INACTIVE_ASSET]
                return 500, {"error": "unexpected"}

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                result = alpaca_broker.list_assets(str(trading), limit=10, query="msft")
                empty = alpaca_broker.list_assets(str(trading), limit=10, query="ZZZ")
            self.assertEqual(result["state"], "ready")
            self.assertEqual(result["query"], "MSFT")
            self.assertEqual([asset["symbol"] for asset in result["assets"]], ["MSFT"])
            self.assertEqual(result["count"], 1)
            self.assertEqual(result["total"], 1)
            self.assertFalse(result["truncated"])
            self.assertEqual(empty["count"], 0)
            self.assertEqual(empty["total"], 0)
            self.assertIn("No assets match", empty["message"])

    def test_asset_list_uses_short_lived_cache(self):
        asset_cache.clear()
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            calls = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                calls.append(path)
                return 200, [ALPACA_ASSET]

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                first = alpaca_broker.list_assets(str(trading), limit=10)
                second = alpaca_broker.list_assets(str(trading), limit=10)
            self.assertEqual(len(calls), 1)
            self.assertEqual(first["count"], 1)
            self.assertEqual(second["count"], 1)

    def test_place_order_uses_paper_endpoint_without_plugin_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            seen = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                seen.append(path)
                return 201, {
                    "id": "order-1",
                    "symbol": "AAPL",
                    "status": "accepted",
                    "qty": "1",
                    "side": "buy",
                    "type": "market",
                }

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                result = alpaca_broker.place_order(
                    {"symbol": "AAPL", "qty": 1, "side": "buy", "type": "market"},
                    str(trading),
                )
            self.assertEqual(result["state"], "accepted")
            self.assertEqual(len(seen), 1)
            self.assertTrue(seen[0].endswith("/v2/orders"))
            self.assertIn("paper-api.alpaca.markets", seen[0])

    def test_place_order_accepts_crypto_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            seen = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                seen.append(path)
                return 201, {
                    "id": "order-2",
                    "symbol": "BTC/USDT",
                    "status": "accepted",
                    "qty": "1",
                    "side": "buy",
                    "type": "market",
                }

            with mock.patch.object(alpaca_broker, "_request_json", side_effect=fake_request):
                result = alpaca_broker.place_order(
                    {"symbol": "BTC/USDT", "qty": 1, "side": "buy", "type": "market"},
                    str(trading),
                )
            self.assertEqual(result["state"], "accepted")
            self.assertEqual(len(seen), 1)
            self.assertIn("paper-api.alpaca.markets", seen[0])

    def test_candles_use_crypto_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            seen = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                seen.append(path)
                return 200, {"bars": {"BTC/USDT": [BAR]}}

            with mock.patch.object(alpaca_candles, "_request_json", side_effect=fake_request):
                result = alpaca_candles.list_candles(
                    {"symbol": "BTC/USDT", "timeframe": "1Day", "limit": 5},
                    str(trading),
                )
            self.assertEqual(result["state"], "ready")
            self.assertEqual(result["count"], 1)
            self.assertIn("/v1beta3/crypto/us/bars?", seen[0])
            self.assertIn("symbols=BTC%2FUSDT", seen[0])
            self.assertNotIn("adjust", seen[0])

    def test_candles_load_equity_bars_without_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            seen = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                seen.append(path)
                return 200, {"bars": [BAR]}

            with mock.patch.object(alpaca_candles, "_request_json", side_effect=fake_request):
                result = alpaca_candles.list_candles(
                    {"symbol": "AAPL", "timeframe": "1Day", "limit": 5},
                    str(trading),
                )
            self.assertEqual(result["state"], "ready")
            self.assertEqual(result["count"], 1)
            self.assertIn("/v2/stocks/AAPL/bars?", seen[0])
            self.assertNotIn("adjust", seen[0])

    def test_candles_fall_back_to_iex_when_recent_sip_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            seen = []

            def fake_request(path, key_id, secret, method="GET", payload=None, **kwargs):
                seen.append(path)
                if "feed=iex" in path:
                    return 200, {"bars": [BAR]}
                return 403, {"message": "subscription does not permit querying recent SIP data"}

            with mock.patch.object(alpaca_candles, "_request_json", side_effect=fake_request):
                result = alpaca_candles.list_candles(
                    {"symbol": "AAPL", "timeframe": "1Day", "limit": 5},
                    str(trading),
                )
            self.assertEqual(result["state"], "ready")
            self.assertEqual(result["count"], 1)
            self.assertEqual(len(seen), 2)
            self.assertIn("feed=iex", seen[1])

    def test_candles_report_empty_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            trading = _write_config(tmp)
            with mock.patch.object(alpaca_candles, "_request_json") as request:
                request.return_value = 200, {"bars": None}
                result = alpaca_candles.list_candles(
                    {"symbol": "AAPL", "timeframe": "1Day", "limit": 5},
                    str(trading),
                )
            self.assertEqual(result["state"], "empty")
            self.assertEqual(result["count"], 0)
            self.assertEqual(result["candles"], [])


if __name__ == "__main__":
    unittest.main()
