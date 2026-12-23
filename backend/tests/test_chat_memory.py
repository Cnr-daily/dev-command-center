import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from backend.command_center.modules.trading_terminal import (
    chat_compactor,
    chat_store,
    hermes_bridge,
)


class ChatMemoryTests(unittest.TestCase):
    def test_transcript_render_and_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            chat_store.append_message("sess-12345678", "user", "first", chat_dir=tmp)
            chat_store.append_message("sess-12345678", "assistant", "reply", chat_dir=tmp)
            messages = chat_store.read_messages("sess-12345678", chat_dir=tmp)
            self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
            self.assertIn("first", chat_store.render_history("sess-12345678", chat_dir=tmp))
            self.assertGreater(chat_store.file_tokens("sess-12345678", chat_dir=tmp), 0)

    def test_compactor_trims_three_times_then_clears(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sess-12345678.jsonl"
            path.write_text(
                "\n".join(
                    json.dumps({"ts": "x", "role": "user", "content": "seed " * 100})
                    for _ in range(20)
                )
                + "\n",
                encoding="utf-8",
            )
            calls = []

            def fake_trim(prompt):
                calls.append(prompt)
                return "compacted"

            compactor = chat_compactor.ChatCompactor(
                trim_model=fake_trim,
                chat_dir=tmp,
                max_tokens=10,
                trims_before_clear=3,
                interval=0.01,
            )
            compactor.compact_file(path)
            self.assertGreaterEqual(len(calls), 3)
            self.assertEqual(path.read_text(encoding="utf-8"), "")
            logs = [
                json.loads(line)
                for line in (Path(tmp) / "compactions.log").read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual([entry["event"] for entry in logs], ["trim", "trim", "trim", "clear"])
            self.assertEqual([entry["trim"] for entry in logs[:3]], [1, 2, 3])

    def test_background_compactor_polls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sess-12345678.jsonl"
            path.write_text("x" * 5000, encoding="utf-8")
            compactor = chat_compactor.ChatCompactor(
                trim_model=lambda prompt: "compacted",
                chat_dir=tmp,
                max_tokens=10,
                trims_before_clear=3,
                interval=0.01,
            )
            compactor.start()
            try:
                deadline = time.time() + 5
                while time.time() < deadline and path.read_text(encoding="utf-8") != "":
                    time.sleep(0.02)
                self.assertEqual(path.read_text(encoding="utf-8"), "")
                logs = []
                deadline = time.time() + 5
                while time.time() < deadline:
                    logs = [
                        json.loads(line)
                        for line in (Path(tmp) / "compactions.log").read_text(encoding="utf-8").splitlines()
                    ]
                    if len(logs) == 4:
                        break
                    time.sleep(0.02)
                self.assertEqual(len(logs), 4)
            finally:
                compactor.stop()


class HermesBridgeChatTests(unittest.TestCase):
    def test_worker_persists_transcript_and_passes_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = chat_store.DEFAULT_CHAT_DIR
            chat_store.DEFAULT_CHAT_DIR = Path(tmp)
            prompts = []

            def fake(message):
                prompts.append(message)
                return {
                    "state": "ready",
                    "reply": f"reply-{len(prompts)}",
                    "model": "test",
                    "reasoning": "none",
                }

            try:
                with mock.patch.object(hermes_bridge, "run_research", side_effect=fake):
                    first = hermes_bridge.start_job("first message", "sess-12345678")
                    self._wait_ready(hermes_bridge, first)
                    second = hermes_bridge.start_job("second message", "sess-12345678")
                    self._wait_ready(hermes_bridge, second)
                self.assertEqual(prompts[0], "first message")
                self.assertIn("first message", prompts[1])
                self.assertIn("reply-1", prompts[1])
                messages = chat_store.read_messages("sess-12345678", chat_dir=tmp)
                self.assertEqual(
                    [message["role"] for message in messages],
                    ["user", "assistant", "user", "assistant"],
                )
                self.assertEqual(messages[1]["content"], "reply-1")
                self.assertNotIn("reasoning", json.dumps(messages).lower())
            finally:
                chat_store.DEFAULT_CHAT_DIR = old_dir

    def _wait_ready(self, bridge, job_id):
        deadline = time.time() + 5
        while time.time() < deadline:
            snapshot = bridge.status(job_id)
            if snapshot and snapshot["state"] == "ready":
                return snapshot
            time.sleep(0.02)
        self.fail(f"job {job_id} did not finish")


if __name__ == "__main__":
    unittest.main()