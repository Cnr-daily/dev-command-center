import unittest

from backend.command_center.modules.trading_terminal.quant import (
    analyze,
    dtw_distance,
    kalman_hedge,
    ols_hedge,
)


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


class QuantTests(unittest.TestCase):
    def test_analyze_accepts_explicit_cointegraded_series(self):
        y, x = cointegrated_pair()
        result = analyze(y, x)
        self.assertEqual(result["state"], "ready")
        self.assertLess(result["adf_pvalue"], 0.05)
        self.assertLess(result["hurst"], 0.5)
        self.assertIn(result["action"], {"LONG_SPREAD", "SHORT_SPREAD", "HOLD", "EXIT"})

    def test_nonstationary_random_walk_is_blocked(self):
        import random

        rng = random.Random(11)
        x = [0.0]
        y = [0.0]
        for _ in range(119):
            x.append(x[-1] + rng.gauss(0.0, 1.0))
            y.append(y[-1] + rng.gauss(0.0, 1.0))
        result = analyze(y, x)
        self.assertEqual(result["action"], "NO_TRADE")

    def test_ols_and_kalman_are_close_on_a_stable_relationship(self):
        y = [3.0 + 1.7 * value + 0.01 * index for index, value in enumerate(range(100))]
        x = [float(value) for value in range(100)]
        _, beta = ols_hedge(y, x)
        self.assertAlmostEqual(beta, 1.7, places=1)
        self.assertAlmostEqual(kalman_hedge(y, x), 1.7, places=1)

    def test_dtw_prefers_a_lagged_match_over_noise(self):
        template = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
        lagged = [0.0, 0.0, 1.0, 2.0, 3.0, 4.0]
        noise = [5.0, -4.0, 2.0, 0.5, -1.0, 3.0]
        self.assertLess(dtw_distance(template, lagged), dtw_distance(template, noise))


if __name__ == "__main__":
    unittest.main()
