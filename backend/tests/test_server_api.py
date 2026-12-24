import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from backend.command_center.app import create_app
from backend.command_center.modules.trading_terminal import alpaca_candles, handler


PROJECT_ROOT = Path(__file__).resolve().parents[2]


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


class FakeSquidInspector:
    def inspect(self):
        return {
            "module": "squid_proxy",
            "state": "active",
            "state_label": "Active",
            "service": {"active_state": "active", "can_reload": True},
            "endpoint": {"port": 3128, "callable_addresses": ["172.20.10.5"], "wildcard_listener": True, "summary": "172.20.10.5:3128 (all interfaces)"},
            "config": {"state": "readable", "path": "/etc/squid/squid.conf", "valid": True, "writable": False, "managed_directory_writable": False, "managed_include_supported": True, "managed_filter_path": "/etc/squid/conf.d/dev-command-center-filter.conf", "access_rules": ["deny !Safe_ports", "allow localnet", "allow authenticated"], "defined_acls": ["allowed_device", "authenticated", "localnet"], "unused_acls": ["allowed_device"], "auth_configured": True, "blocked_domains": []},
            "service_actions_enabled": True,
        }


class FlaskHostTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(squid_inspector=FakeSquidInspector())
        self.client = self.app.test_client()

    def packet(self, index=2001, source="frontend", destination="repositories", payload=None):
        return {"index": index, "source": source, "destination": destination, "payload": payload or {}}

    def test_root_and_feature_pages_are_hosted(self):
        for path in ("/", "/repositories.html", "/workers.html", "/squid.html", "/trading-terminal.html"):
            with self.subTest(path=path):
                response = self.client.get(path)
                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b"<!doctype html>", response.data.lower())
                finally:
                    response.close()

    def test_server_entrypoint_lives_at_repository_root(self):
        venv_python = PROJECT_ROOT / ".venv/bin/python"
        interpreter = venv_python if venv_python.exists() else Path(sys.executable)
        result = subprocess.run(
            [str(interpreter), "-c", "import server; assert server.app"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((PROJECT_ROOT / "backend/server.py").exists())

    def test_server_entrypoint_moves_to_another_port_when_preferred_port_is_busy(self):
        import socket

        import server

        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            preferred = occupied.getsockname()[1]
            chosen = server.find_free_port(start=preferred)
            self.assertGreater(chosen, preferred)
            with socket.socket() as follow_up:
                follow_up.bind(("127.0.0.1", chosen))
                self.assertEqual(follow_up.getsockname()[1], chosen)

    def test_frontend_assets_are_hosted_from_frontend_only(self):
        response = self.client.get("/assets/css/base.css")
        try:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b".sidebar", response.data)
        finally:
            response.close()
        response = self.client.get("/assets/js/api/dispatch.mjs")
        try:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"buildApiPacket", response.data)
        finally:
            response.close()
        response = self.client.get("/README.md")
        try:
            self.assertEqual(response.status_code, 404)
        finally:
            response.close()

    def test_index_dispatches_to_each_registered_module(self):
        cases = (
            (1001, "overview", "ready"),
            (2001, "repositories", "not_configured"),
            (3001, "cloudflare_workers", "not_connected"),
            (4001, "squid_proxy", "active"),
            (5001, "trading_terminal", "quant_lab_ready"),
            (6001, "model_dashboard", "ready"),
        )
        for index, destination, expected_state in cases:
            with self.subTest(index=index):
                response = self.client.post(
                    "/api/dispatch",
                    json=self.packet(index=index, destination=destination),
                )
                self.assertEqual(response.status_code, 200)
                body = response.get_json()
                self.assertEqual(body["index"], index)
                self.assertEqual(body["destination"], destination)
                self.assertEqual(body["data"]["state"], expected_state)

    def test_github_route_rejects_invalid_reference(self):
        response = self.client.post(
            "/api/dispatch",
            json=self.packet(index=2002, destination="github", payload={"repository": "bad repo"}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"]["state"], "invalid_request")

    def test_trading_quant_route_accepts_explicit_series(self):
        status = self.client.post("/api/dispatch", json=self.packet(index=5001, destination="trading_terminal"))
        self.assertNotIn("sample", status.get_json()["data"])
        y, x = cointegrated_pair()
        response = self.client.post(
            "/api/dispatch",
            json=self.packet(
                index=5002,
                destination="trading_terminal",
                payload={"prices_y": y, "prices_x": x},
            ),
        )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()["data"]
        self.assertEqual(body["state"], "ready")
        self.assertLess(body["adf_pvalue"], 0.05)
        self.assertIn(body["action"], {"LONG_SPREAD", "SHORT_SPREAD", "HOLD", "EXIT"})

    def test_alpaca_asset_order_and_candle_routes(self):
        with mock.patch.object(
            handler.alpaca_broker,
            "list_assets",
            return_value={
                "state": "ready",
                "broker": "alpaca",
                "paper": True,
                "count": 2,
                "assets": [{"symbol": "AAPL", "name": "Apple"}],
            },
        ), mock.patch.object(
            handler.alpaca_broker,
            "place_order",
            return_value={"state": "accepted", "broker": "alpaca", "paper": True, "order": {"id": "order-1"}},
        ), mock.patch.object(
            alpaca_candles,
            "list_candles",
            return_value={
                "state": "ready",
                "broker": "alpaca",
                "symbol": "AAPL",
                "timeframe": "1Day",
                "count": 2,
                "candles": [{"t": "2026-12-20T00:00:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 3}],
            },
        ):
            assets = self.client.post(
                "/api/dispatch",
                json=self.packet(index=5007, destination="trading_terminal", payload={"limit": 10}),
            )
            order = self.client.post(
                "/api/dispatch",
                json=self.packet(
                    index=5008,
                    destination="trading_terminal",
                    payload={"symbol": "AAPL", "qty": 2, "side": "buy", "type": "market"},
                ),
            )
            candles = self.client.post(
                "/api/dispatch",
                json=self.packet(
                    index=5009,
                    destination="trading_terminal",
                    payload={"symbol": "AAPL", "timeframe": "1Day", "limit": 10},
                ),
            )
        self.assertEqual(assets.status_code, 200)
        self.assertEqual(assets.get_json()["data"]["state"], "ready")
        self.assertEqual(assets.get_json()["data"]["count"], 2)
        self.assertEqual(order.status_code, 200)
        self.assertEqual(order.get_json()["data"]["state"], "accepted")
        self.assertEqual(candles.status_code, 200)
        self.assertEqual(candles.get_json()["data"]["symbol"], "AAPL")
        self.assertEqual(candles.get_json()["data"]["count"], 2)

    def test_unknown_index_is_rejected(self):
        response = self.client.post("/api/dispatch", json=self.packet(index=9999))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "unknown_index")

    def test_source_and_destination_mismatches_are_rejected(self):
        bad_source = self.client.post(
            "/api/dispatch", json=self.packet(source="untrusted-client")
        )
        bad_destination = self.client.post(
            "/api/dispatch", json=self.packet(destination="squid_proxy")
        )
        self.assertEqual(bad_source.status_code, 403)
        self.assertEqual(bad_destination.status_code, 409)

    def test_malformed_packets_and_non_json_are_rejected(self):
        for packet in (
            {"index": True, "source": "frontend", "destination": "overview", "payload": {}},
            {"index": 2001, "source": "frontend", "destination": "repositories", "payload": []},
            {"index": 2001, "source": "frontend", "destination": "repositories"},
        ):
            with self.subTest(packet=packet):
                response = self.client.post("/api/dispatch", json=packet)
                self.assertEqual(response.status_code, 400)
        response = self.client.post("/api/dispatch", data="not-json")
        self.assertEqual(response.status_code, 400)

    def test_health_is_local_api_readiness_not_integration_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ready")
        self.assertEqual(response.get_json()["route_count"], 22)

    def test_squid_status_returns_realistic_data_shape(self):
        response = self.client.post(
            "/api/dispatch",
            json=self.packet(index=4001, destination="squid_proxy"),
        )
        body = response.get_json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["endpoint"]["port"], 3128)
        self.assertTrue(body["endpoint"]["wildcard_listener"])
        self.assertFalse(body["config"]["writable"])

    def test_squid_filter_preview_and_control_require_operator_consent(self):
        preview = self.client.post(
            "/api/dispatch",
            json=self.packet(index=4002, destination="squid_proxy", payload={"domains": ["Example.com"]}),
        )
        self.assertEqual(preview.status_code, 200)
        self.assertIn("http_access deny", preview.get_json()["data"]["config_preview"])
        apply_response = self.client.post(
            "/api/dispatch",
            json=self.packet(index=4003, destination="squid_proxy", payload={"domains": ["example.com"]}),
        )
        service_response = self.client.post(
            "/api/dispatch",
            json=self.packet(index=4004, destination="squid_proxy", payload={"action": "stop"}),
        )
        self.assertEqual(apply_response.status_code, 403)
        self.assertEqual(service_response.status_code, 403)

    def test_nonlocal_host_is_rejected(self):
        response = self.client.get("/", headers={"Host": "unexpected.example"})
        self.assertEqual(response.status_code, 400)
        response.close()

    def test_trading_route_cannot_enable_execution(self):
        response = self.client.post(
            "/api/dispatch",
            json=self.packet(index=5001, destination="trading_terminal"),
        )
        data = response.get_json()["data"]
        self.assertFalse(data["execution_enabled"])
        self.assertEqual(data["market_data"], "offline")

    def test_api_body_size_is_bounded(self):
        response = self.client.post(
            "/api/dispatch",
            data=b"{" + b" " * (1024 * 1024 + 100) + b"}",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 413)
        self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
