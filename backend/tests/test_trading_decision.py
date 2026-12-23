import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.command_center.modules.trading_terminal import decide, news, skills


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


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.history = Path(self.temp.name) / "decisions.jsonl"
        self._old_history = os.environ.get("TRADING_HISTORY")
        os.environ["TRADING_HISTORY"] = str(self.history)
        self.news = {
            "state": "ok",
            "items": [{"title": "Rally lifts risk appetite", "source": "CNN Business"}],
            "sources": [{"source": "CNN Business", "state": "ok", "items": 1}],
            "bias": "bullish",
            "score": 1,
            "confidence": "low",
            "speculation": {"bias": "bullish", "horizon": "next 1-5 sessions"},
        }

    def tearDown(self):
        if self._old_history is None:
            os.environ.pop("TRADING_HISTORY", None)
        else:
            os.environ["TRADING_HISTORY"] = self._old_history
        self.temp.cleanup()

    def _call(self, **payload):
        with mock.patch.object(news, "fetch_news", return_value=self.news):
            return decide.decide(payload)

    def test_decision_is_advisory_and_logs_a_redacted_record(self):
        y, x = cointegrated_pair()
        body = self._call(
            prices_y=y,
            prices_x=x,
            window=30,
            autonomous=True,
            initial_investment=1000.0,
            broker="alpaca",
            market="Alpaca · paper",
        )
        self.assertEqual(body["state"], "ready")
        self.assertEqual(body["guards"]["state"], "ok")
        self.assertEqual(body["decision"]["authority"], "second_to_last")
        self.assertEqual(body["decision"]["reference_skill"], "trading-trade-brain")
        self.assertIn(body["decision"]["action"], {"LONG_SPREAD", "SHORT_SPREAD", "NO_TRADE"})
        self.assertGreaterEqual(body["decision"]["estimated_win_percent"], 0)
        self.assertLessEqual(body["decision"]["estimated_loss_percent"], 100)
        self.assertEqual(body["history"]["state"], "written")
        self.assertEqual(body["history"]["entries"], 1)

        lines = self.history.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["action"], body["decision"]["action"])
        self.assertEqual(record["initial_investment"], 1000.0)
        self.assertNotIn("prices_y", record)
        self.assertNotIn("prices_x", record)
        self.assertNotIn("secret_key", record)
        self.assertNotIn("key_id", record)

    def test_blocked_when_required_skills_are_missing(self):
        y, x = cointegrated_pair()
        with mock.patch.object(skills, "guard_status", return_value={
            "state": "blocked",
            "skills": {},
            "missing_skills": ["trading-trade-brain"],
            "missing_guards": [],
        }):
            body = self._call(prices_y=y, prices_x=x, window=30)
        self.assertEqual(body["state"], "blocked")
        self.assertIn("skill", body["message"].lower())
        self.assertEqual(body["history"]["state"], "written")
        record = json.loads(self.history.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(record["action"], "NO_TRADE")
        self.assertEqual(record["autonomy"], "blocked")

    def test_news_is_optional_and_never_required_for_a_quant_read(self):
        y, x = cointegrated_pair()
        body = self._call(prices_y=y, prices_x=x, window=30, news=False)
        self.assertEqual(body["state"], "ready")
        self.assertEqual(body["news"]["state"], "unavailable")
        self.assertEqual(body["decision"]["news_bias"], "neutral")


if __name__ == "__main__":
    unittest.main()