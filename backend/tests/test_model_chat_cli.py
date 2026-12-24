import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "model_chat.py"


def load_script():
    spec = importlib.util.spec_from_file_location("model_chat", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ModelChatTriggerTests(unittest.TestCase):
    def setUp(self):
        self.module = load_script()

    def test_trigger_enqueues_and_polls_until_ready(self):
        calls = []

        def fake_post(base_url, index, payload, timeout=10.0):
            calls.append((index, payload))
            if index == self.module.START_INDEX:
                return {"state": "queued", "job_id": "job-1"}
            return {"state": "ready", "reply": "MODEL_OK", "id": "job-1"}

        self.module._post = fake_post
        job = self.module.trigger("http://dashboard.test", "hello")
        self.assertEqual(job["reply"], "MODEL_OK")
        self.assertEqual(calls[0][0], self.module.START_INDEX)
        self.assertEqual(calls[0][1]["message"], "hello")
        self.assertTrue(calls[0][1]["session_id"])
        self.assertEqual(calls[-1][0], self.module.POLL_INDEX)

    def test_trigger_requires_a_message(self):
        with self.assertRaises(ValueError):
            self.module.trigger("http://dashboard.test", "   ")

    def test_trigger_surfaces_model_errors(self):
        def fake_post(base_url, index, payload, timeout=10.0):
            if index == self.module.START_INDEX:
                return {"state": "queued", "job_id": "job-2"}
            return {"state": "error", "error": "model unavailable"}

        self.module._post = fake_post
        with self.assertRaises(RuntimeError):
            self.module.trigger("http://dashboard.test", "hello", timeout=1)

    def test_cli_prints_reply_and_json(self):
        calls = []

        def fake_post(base_url, index, payload, timeout=10.0):
            calls.append(index)
            if index == self.module.START_INDEX:
                return {"state": "queued", "job_id": "job-3"}
            return {"state": "ready", "reply": "OK", "id": "job-3"}

        self.module._post = fake_post
        import contextlib
        import io

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(
                self.module.main(["--message", "hi", "--json"]),
                0,
            )
        self.assertEqual(calls[0], self.module.START_INDEX)
        self.assertIn('"reply": "OK"', buffer.getvalue())


if __name__ == "__main__":
    unittest.TestCase.main()