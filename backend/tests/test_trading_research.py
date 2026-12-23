import subprocess
import time
import unittest
from unittest.mock import patch

from backend.command_center.app import create_app
from backend.command_center.modules.trading_terminal import hermes_bridge, research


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


def independent_pair(count=200, seed=11):
    import random

    rng = random.Random(seed)
    y = [rng.gauss(0.0, 1.0) for _ in range(count)]
    x = [rng.gauss(0.0, 1.0) for _ in range(count)]
    return y, x


class ResearchRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()

    def packet(self, index, payload=None, destination="trading_terminal"):
        return {
            "index": index,
            "source": "frontend",
            "destination": destination,
            "payload": payload or {},
        }

    def post(self, index, payload=None):
        response = self.client.post("/api/dispatch", json=self.packet(index, payload))
        self.assertEqual(response.status_code, 200)
        return response.get_json()["data"]

    def test_discover_pairs_ranks_a_cointegrated_pair(self):
        y, x = cointegrated_pair()
        body = self.post(5003, {"series": {"Y": y, "X": x}, "limit": 5})
        self.assertEqual(body["state"], "ready")
        self.assertEqual(body["series_count"], 2)
        self.assertEqual(len(body["pairs"]), 1)
        pair = body["pairs"][0]
        self.assertEqual({pair["asset_y"], pair["asset_x"]}, {"Y", "X"})
        expected_y = y if pair["asset_y"] == "Y" else x
        expected_x = x if pair["asset_y"] == "Y" else y
        self.assertEqual(pair["prices_y"], expected_y)
        self.assertEqual(pair["prices_x"], expected_x)

    def test_discover_pairs_rejects_unequal_series(self):
        body = self.post(5003, {"series": {"A": [1, 2, 3], "B": [1, 2]}})
        self.assertEqual(body["state"], "invalid_request")

    def test_stress_test_returns_base_and_scenarios(self):
        y, x = cointegrated_pair()
        body = self.post(5004, {"prices_y": y, "prices_x": x, "window": 30})
        self.assertEqual(body["state"], "ready")
        self.assertIn("base", body)
        self.assertEqual(len(body["scenarios"]), 4)
        self.assertEqual(len(body["base_spread"]), len(y))
        self.assertEqual({item["scenario"] for item in body["scenarios"]}, {
            "level_shift_y",
            "scale_y",
            "lag_x",
            "noise_y",
        })

    def test_stress_test_rejects_unknown_scenario(self):
        y, x = cointegrated_pair()
        body = self.post(5004, {"prices_y": y, "prices_x": x, "scenarios": ["magic"]})
        self.assertEqual(body["state"], "invalid_request")

    def test_chat_start_and_status_are_background_job_contracts(self):
        queued = self.post(5005, {"message": "research this pair"})
        self.assertEqual(queued["state"], "queued")
        self.assertTrue(queued["job_id"])

        with patch.object(
            hermes_bridge,
            "run_research",
            return_value={
                "state": "ready",
                "reply": "Research reply",
                "model": hermes_bridge.MODEL,
                "reasoning": hermes_bridge.REASONING,
                "skills": list(hermes_bridge.SKILL_NAMES),
            },
        ):
            deadline = time.time() + 5
            body = {}
            while time.time() < deadline:
                body = self.post(5006, {"job_id": queued["job_id"]})
                if body["state"] == "ready":
                    break
                time.sleep(0.05)
            self.assertEqual(body["state"], "ready")
            self.assertEqual(body["reply"], "Research reply")
            self.assertEqual(body["model"], hermes_bridge.MODEL)
            self.assertEqual(body["reasoning"], "ultra")
            self.assertNotIn("message", body)

    def test_chat_rejects_empty_message_and_unknown_job(self):
        self.assertEqual(self.post(5005, {"message": "   "})["state"], "invalid_request")
        self.assertEqual(self.post(5006, {"job_id": "missing"})["state"], "invalid_request")

    def test_run_research_command_uses_model_reasoning_and_skills(self):
        completed = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="Research note\n\nsession_id: abc123\n",
            stderr="",
        )
        with patch.object(hermes_bridge.subprocess, "run", return_value=completed) as run:
            result = hermes_bridge.run_research("hello")
        command = run.call_args.args[0]
        self.assertIn("-m", command)
        self.assertIn(hermes_bridge.MODEL, command)
        self.assertIn("--reasoning", command)
        self.assertIn("ultra", command)
        self.assertIn("-s", command)
        self.assertIn(hermes_bridge.SKILLS_ARG, command)
        self.assertEqual(result["reply"], "Research note")

    def test_run_research_missing_binary_is_reported(self):
        with patch.object(hermes_bridge.subprocess, "run", side_effect=FileNotFoundError()):
            with self.assertRaises(hermes_bridge.HermesError) as caught:
                hermes_bridge.run_research("hello")
        self.assertIn("Hermes is not available", str(caught.exception))

    def test_run_research_surfaces_nonzero_exit(self):
        completed = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout="",
            stderr="model unavailable\nsession_id: abc\n",
        )
        with patch.object(hermes_bridge.subprocess, "run", return_value=completed):
            with self.assertRaises(hermes_bridge.HermesError) as caught:
                hermes_bridge.run_research("hello")
        self.assertIn("model unavailable", str(caught.exception))
        self.assertNotIn("session_id", str(caught.exception))


if __name__ == "__main__":
    unittest.main()