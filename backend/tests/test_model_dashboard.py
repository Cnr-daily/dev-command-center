import time
import unittest
from unittest import mock

from backend.command_center.app import create_app
from backend.command_center.model_runtime import runner


class ModelDashboardRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()

    def packet(self, index, payload=None, source="frontend", destination="model_dashboard"):
        return {
            "index": index,
            "source": source,
            "destination": destination,
            "payload": payload or {},
        }

    def post(
        self,
        index,
        payload=None,
        source="frontend",
        destination="model_dashboard",
    ):
        return self.client.post(
            "/api/dispatch",
            json=self.packet(index, payload, source, destination),
        )

    def test_status_reports_model_runtime_and_recent_jobs(self):
        body = self.post(6001).get_json()["data"]
        self.assertEqual(body["module"], "model_dashboard")
        self.assertEqual(body["model"], "upstage/solar-mini-4-5:free")
        self.assertEqual(body["reasoning"], "ultra")
        self.assertIn(body["worker"], {"stopped", "idle", "running", "queued"})
        self.assertIsInstance(body["recent_jobs"], list)
        self.assertGreaterEqual(body["limits"]["message"], 1000)

    def test_start_and_poll_return_a_final_reply(self):
        with mock.patch.object(
            runner,
            "run_hermes",
            return_value={
                "state": "ready",
                "reply": "CONSOLE_OK",
                "model": "upstage/solar-mini-4-5:free",
                "reasoning": "ultra",
            },
        ):
            started = self.post(6002, {"message": "hello", "session_id": "test-session-123"})
            self.assertEqual(started.status_code, 200)
            data = started.get_json()["data"]
            self.assertEqual(data["state"], "queued")
            self.assertTrue(data["job_id"])

            deadline = time.time() + 5
            body = None
            while time.time() < deadline:
                body = self.post(6003, {"job_id": data["job_id"]}).get_json()["data"]
                if body["state"] in {"ready", "error"}:
                    break
                time.sleep(0.05)

        self.assertIsNotNone(body)
        self.assertEqual(body["state"], "ready")
        self.assertEqual(body["reply"], "CONSOLE_OK")
        self.assertEqual(body["model"], "upstage/solar-mini-4-5:free")

    def test_start_rejects_empty_message(self):
        body = self.post(6002, {"message": "   "}).get_json()["data"]
        self.assertEqual(body["state"], "invalid_request")

    def test_poll_rejects_unknown_job(self):
        body = self.post(6003, {"job_id": "unknown"}).get_json()["data"]
        self.assertEqual(body["state"], "invalid_request")

    def test_route_guard_enforces_source_and_destination(self):
        bad_source = self.post(6002, {"message": "hello"}, source="untrusted-client")
        bad_destination = self.client.post(
            "/api/dispatch",
            json=self.packet(6002, {"message": "hello"}, destination="overview"),
        )
        self.assertEqual(bad_source.status_code, 403)
        self.assertEqual(bad_destination.status_code, 409)


if __name__ == "__main__":
    unittest.main()