"""Hermes paper recommendation parsing and the 5010/5011 routes."""

import json
import time
import unittest
from unittest import mock

from backend.command_center.app import create_app
from backend.command_center.modules.trading_terminal import decide as decision_module
from backend.command_center.modules.trading_terminal import hermes_recommendation as jobs
from backend.command_center.modules.trading_terminal.recommendation_parsing import parse_recommendation


LONG_RESEARCH = {
    "state": "ready",
    "analysis": {
        "action": "LONG_SPREAD",
        "reason": "Spread is cheap; long Y and hedge X.",
        "hedge_ratio": 2.0,
        "adf_pvalue": 0.001,
        "hurst": 0.1,
        "z_score": -2.4,
        "window": 30,
    },
    "decision": {
        "action": "LONG_SPREAD",
        "autonomy": "review",
        "estimated_win_rate": 0.62,
        "reward_risk_ratio": 1.8,
        "timespan": "swing",
        "news_bias": "neutral",
    },
}

NO_TRADE_RESEARCH = {
    "state": "ready",
    "analysis": {
        "action": "NO_TRADE",
        "reason": "The pair is not cointegrated enough for a paper trade.",
        "hedge_ratio": None,
        "adf_pvalue": 0.4,
        "hurst": 0.5,
        "z_score": 0.2,
        "window": 30,
    },
    "decision": {
        "action": "NO_TRADE",
        "autonomy": "review",
        "estimated_win_rate": 0.5,
        "reward_risk_ratio": 1.0,
        "timespan": "swing",
        "news_bias": "neutral",
    },
}

HERMES_ORDER = {
    "symbol": "AAPL",
    "side": "buy",
    "qty": 2,
    "order_type": "market",
    "limit_price": None,
    "stop_price": None,
    "time_in_force": "day",
    "rationale": "Paper entry aligned with the cheap spread signal.",
    "risks": ["Research only.", "Paper-only; no live execution."],
    "confidence": 0.61,
    "paper_only": True,
}


class RecommendationParsingTests(unittest.TestCase):
    def test_accepts_valid_paper_order(self):
        order = parse_recommendation(json.dumps(HERMES_ORDER), ["AAPL"])
        self.assertIsNotNone(order)
        self.assertEqual(order["symbol"], "AAPL")
        self.assertEqual(order["qty"], 2)
        self.assertTrue(order["paper_only"])

    def test_extracts_json_from_prose(self):
        reply = "Here is the proposal: " + json.dumps(HERMES_ORDER) + " Review it."
        order = parse_recommendation(reply, ["AAPL"])
        self.assertIsNotNone(order)
        self.assertEqual(order["symbol"], "AAPL")

    def test_rejects_live_or_foreign_orders(self):
        live = {**HERMES_ORDER, "paper_only": False}
        self.assertIsNone(parse_recommendation(json.dumps(live), ["AAPL"]))
        foreign = {**HERMES_ORDER, "symbol": "MSFT"}
        self.assertIsNone(parse_recommendation(json.dumps(foreign), ["AAPL"]))

    def test_requires_limit_price_for_limit_orders(self):
        limit = {**HERMES_ORDER, "order_type": "limit", "limit_price": None}
        self.assertIsNone(parse_recommendation(json.dumps(limit), ["AAPL"]))


class HermesRecommendationRouteTests(unittest.TestCase):
    def _client(self):
        return create_app().test_client()

    def _dispatch(self, client, index, payload):
        response = client.post(
            "/api/dispatch",
            json={"index": index, "source": "frontend", "destination": "trading_terminal", "payload": payload},
        )
        body = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status"], "ok")
        return body["data"]

    def _payload(self):
        return {
            "prices_y": [100 + index * 0.1 for index in range(40)],
            "prices_x": [50 + index * 0.05 for index in range(40)],
            "window": 30,
            "pair": "TEST/TEST",
            "symbol": "AAPL",
            "side": "buy",
            "qty": 2,
            "order_type": "market",
            "time_in_force": "day",
            "initial_investment": 1000,
        }

    def _poll(self, client, job_id):
        deadline = time.time() + 5
        while time.time() < deadline:
            status = self._dispatch(client, 5011, {"job_id": job_id})
            if status.get("state") in ("ready", "error"):
                return status
            time.sleep(0.05)
        self.fail("recommendation job did not finish")

    def test_job_returns_hermes_order(self):
        with mock.patch.object(decision_module, "decide", lambda payload: LONG_RESEARCH), mock.patch.object(
            jobs, "run_research", lambda prompt: {"reply": json.dumps(HERMES_ORDER)}
        ):
            client = self._client()
            queued = self._dispatch(client, 5010, self._payload())
            self.assertEqual(queued["state"], "queued")
            status = self._poll(client, queued["job_id"])
            self.assertEqual(status["state"], "ready")
            recommendation = status["recommendation"]
            self.assertEqual(recommendation["source"], "hermes")
            self.assertEqual(recommendation["recommended_order"]["symbol"], "AAPL")
            self.assertEqual(recommendation["recommended_order"]["qty"], 2)
            self.assertTrue(recommendation["paper_only"])

    def test_no_trade_returns_fallback_without_job(self):
        with mock.patch.object(decision_module, "decide", lambda payload: NO_TRADE_RESEARCH):
            client = self._client()
            result = self._dispatch(client, 5010, self._payload())
            self.assertEqual(result["state"], "ready")
            self.assertEqual(result["recommendation"]["action"], "NO_TRADE")
            self.assertIsNone(result["recommendation"]["recommended_order"])
            self.assertNotIn("job_id", result)

    def test_unparseable_hermes_output_falls_back(self):
        with mock.patch.object(decision_module, "decide", lambda payload: LONG_RESEARCH), mock.patch.object(
            jobs, "run_research", lambda prompt: {"reply": "I cannot recommend an order."}
        ):
            client = self._client()
            queued = self._dispatch(client, 5010, self._payload())
            status = self._poll(client, queued["job_id"])
            self.assertEqual(status["state"], "ready")
            self.assertIsNone(status.get("recommendation"))
            self.assertEqual(status["fallback"]["source"], "deterministic")
            self.assertEqual(status["fallback"]["recommended_order"]["symbol"], "AAPL")

    def test_invalid_payload_and_unknown_job(self):
        client = self._client()
        invalid = self._dispatch(
            client,
            5010,
            {"prices_y": [1, 2, 3], "prices_x": [4, 5, 6], "symbol": "AAPL", "side": "buy", "qty": 1, "order_type": "market", "window": 30},
        )
        self.assertEqual(invalid["state"], "invalid_request")
        unknown = self._dispatch(client, 5011, {"job_id": "missing"})
        self.assertEqual(unknown["state"], "invalid_request")