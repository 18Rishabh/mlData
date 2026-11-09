import unittest

from app.services.iv_stats import iv_percentile, iv_rank, skew_points


HISTORY = [float(v) for v in range(10, 30)]  # 20 values, 10..29


class IvRankTests(unittest.TestCase):
    def test_rank_is_position_in_lookback_range(self):
        # (19.5 - 10) / (29 - 10) = 50
        self.assertAlmostEqual(iv_rank(19.5, HISTORY), 50.0, places=2)

    def test_rank_is_clamped_to_0_100(self):
        self.assertEqual(iv_rank(40.0, HISTORY), 100.0)
        self.assertEqual(iv_rank(1.0, HISTORY), 0.0)

    def test_percentile_counts_values_below_current(self):
        # values below 20 are 10..19 -> 10 of 20 -> 50%
        self.assertAlmostEqual(iv_percentile(20.0, HISTORY), 50.0, places=2)

    def test_short_or_flat_history_is_none_not_a_rank(self):
        self.assertIsNone(iv_rank(15.0, HISTORY[:10]))
        self.assertIsNone(iv_percentile(15.0, HISTORY[:10]))
        self.assertIsNone(iv_rank(15.0, [12.0] * 25))

    def test_missing_values_are_skipped_not_zero(self):
        history = HISTORY + [None, 0, float("nan")]
        self.assertAlmostEqual(iv_rank(19.5, history), 50.0, places=2)

    def test_invalid_current_is_none(self):
        self.assertIsNone(iv_rank(None, HISTORY))
        self.assertIsNone(iv_rank(0, HISTORY))
        self.assertIsNone(iv_percentile(-3, HISTORY))


class SkewTests(unittest.TestCase):
    def rows(self, pe_iv_low=16.0, ce_iv_high=14.0):
        out = []
        for k in range(22000, 23100, 100):
            out.append({"strike": float(k), "ce_iv": 15.0, "pe_iv": 15.0})
        out[0]["pe_iv"] = pe_iv_low        # 22000 is nearest to 22500 * 0.97 = 21825
        out[-1]["ce_iv"] = ce_iv_high      # 23000 is nearest to 22500 * 1.03 = 23175
        return out

    def test_skew_is_put_iv_minus_call_iv_at_symmetric_offsets(self):
        out = skew_points(self.rows(), spot=22500.0)
        self.assertEqual(out["put_strike"], 22000.0)
        self.assertEqual(out["call_strike"], 23000.0)
        self.assertAlmostEqual(out["skew_points"], 2.0, places=4)
        self.assertIn("assumption", out["note"])

    def test_missing_iv_on_either_side_is_none(self):
        rows = self.rows()
        rows[0]["pe_iv"] = None
        self.assertIsNone(skew_points(rows, spot=22500.0))

    def test_invalid_spot_or_too_few_strikes_is_none(self):
        self.assertIsNone(skew_points(self.rows(), spot=0))
        self.assertIsNone(skew_points([{"strike": 22500.0, "ce_iv": 15, "pe_iv": 15}], spot=22500.0))


if __name__ == "__main__":
    unittest.main()
