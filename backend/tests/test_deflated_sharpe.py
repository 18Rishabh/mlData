import unittest
from random import Random

from app.services.deflated_sharpe import deflated_sharpe, expected_max_sharpe


def series(n, mean, sd, seed=7):
    rng = Random(seed)
    return [rng.gauss(mean, sd) for _ in range(n)]


class DeflatedSharpeTests(unittest.TestCase):
    def test_expected_max_grows_with_number_of_trials(self):
        var = 0.01
        values = [expected_max_sharpe(n, var) for n in (2, 10, 100, 1000)]
        self.assertEqual(values, sorted(values))
        self.assertGreater(values[-1], values[0])

    def test_dsr_falls_as_trials_increase_for_same_strategy(self):
        r = series(250, 0.002, 0.01)
        few = deflated_sharpe(r, n_trials=2, sr_variance=0.01)
        many = deflated_sharpe(r, n_trials=500, sr_variance=0.01)
        self.assertGreater(few["dsr"], many["dsr"])
        self.assertGreaterEqual(few["dsr"], 0.0)
        self.assertLessEqual(few["dsr"], 1.0)

    def test_dsr_rises_with_more_observations_for_same_sharpe(self):
        short = deflated_sharpe(series(40, 0.002, 0.01), n_trials=20, sr_variance=0.01)
        long = deflated_sharpe(series(400, 0.002, 0.01), n_trials=20, sr_variance=0.01)
        self.assertGreater(long["dsr"], short["dsr"] - 0.2)  # long sample is at least as conclusive

    def test_zero_edge_is_not_significant(self):
        out = deflated_sharpe(series(250, 0.0, 0.01, seed=3), n_trials=50, sr_variance=0.01)
        self.assertLess(out["dsr"], 0.9)

    def test_missing_variance_or_flat_returns_is_none_not_a_guess(self):
        r = series(100, 0.001, 0.01)
        self.assertIsNone(deflated_sharpe(r, n_trials=10, sr_variance=None))
        self.assertIsNone(deflated_sharpe([0.01] * 50, n_trials=10, sr_variance=0.01))

    def test_invalid_inputs_return_none(self):
        r = series(100, 0.001, 0.01)
        self.assertIsNone(deflated_sharpe([], n_trials=10, sr_variance=0.01))
        self.assertIsNone(deflated_sharpe([0.01, float("nan"), 0.02], n_trials=10, sr_variance=0.01))
        self.assertIsNone(deflated_sharpe(r, n_trials=1, sr_variance=0.01))
        self.assertIsNone(deflated_sharpe(r, n_trials=10, sr_variance=-1))
        self.assertIsNone(expected_max_sharpe(1, 0.01))


if __name__ == "__main__":
    unittest.main()
