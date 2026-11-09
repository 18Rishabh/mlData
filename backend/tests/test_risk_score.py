import unittest

from app.services.risk_score import RiskInputs, assess


def base(**overrides):
    values = dict(
        premium=100.0,
        delta=0.5,
        theta_per_hour=2.0,
        spread=2.0,
        round_trip_cost=0.5,
        holding_minutes=30,
        spot=22000.0,
        iv_pct=15.0,
        atr_points=10.0,
        bar_minutes=5.0,
    )
    values.update(overrides)
    return RiskInputs(**values)


class RiskScoreTests(unittest.TestCase):
    def test_required_move_matches_hand_calculation(self):
        result = assess(base())
        # (1.0 half spread + 0.5 costs + 2.0 * 0.5 h theta) / 0.5 delta = 5 points
        self.assertEqual(result["status"], "OK")
        self.assertAlmostEqual(result["required_move_points"], 5.0)
        # 22000 * 15% * sqrt(30 / 94500) = 58.8 points by IV
        self.assertAlmostEqual(result["typical_move_iv_points"], 58.8, places=1)
        self.assertEqual(result["penalties"], [])

    def test_iv_is_preferred_and_atr_is_the_fallback(self):
        atr_only = assess(base(spot=None, iv_pct=None))
        self.assertEqual(atr_only["status"], "OK")
        self.assertIsNone(atr_only["typical_move_iv_points"])
        # 10 * sqrt(30 / 5) = 24.49 points
        self.assertAlmostEqual(atr_only["typical_move_points"], 24.49, places=2)

    def test_missing_typical_source_is_not_zero(self):
        result = assess(base(spot=None, iv_pct=None, atr_points=None))
        self.assertEqual(result["status"], "INSUFFICIENT DATA")
        self.assertIsNone(result["score"])
        self.assertIsNone(result["ratio"])
        self.assertTrue(any("typical move source" in m for m in result["missing"]))

    def test_missing_spread_blocks_scoring(self):
        result = assess(base(spread=None))
        self.assertEqual(result["status"], "INSUFFICIENT DATA")
        self.assertIsNone(result["required_move_points"])

    def test_nan_inputs_are_missing_not_scored(self):
        nan = float("nan")
        self.assertEqual(assess(base(spread=nan))["status"], "INSUFFICIENT DATA")
        self.assertEqual(assess(base(round_trip_cost=nan))["status"], "INSUFFICIENT DATA")
        self.assertEqual(assess(base(theta_per_hour=nan))["status"], "INSUFFICIENT DATA")
        self.assertEqual(assess(base(premium=nan))["status"], "INSUFFICIENT DATA")
        self.assertEqual(assess(base(delta=nan))["status"], "INSUFFICIENT DATA")

    def test_zero_atr_is_not_treated_as_a_typical_move(self):
        result = assess(base(spot=None, iv_pct=None, atr_points=0.0))
        self.assertEqual(result["status"], "INSUFFICIENT DATA")

    def test_large_required_move_is_no_trade(self):
        # Huge theta and spread against a quiet market.
        result = assess(base(theta_per_hour=30.0, spread=3.0, iv_pct=5.0, holding_minutes=120))
        self.assertEqual(result["status"], "OK")
        self.assertGreaterEqual(result["ratio"], 1.0)
        self.assertTrue(result["verdict"].startswith("NO TRADE"))

    def test_penalties_are_listed_and_capped_at_100(self):
        result = assess(
            base(
                spread=15.0,  # 15% of premium
                theta_per_hour=20.0,  # 20% of premium per hour
                iv_percentile=90,
                days_to_expiry=0,
                minutes_since_open=300,
                strike_distance_atr=2.5,
                event_within_window=True,
            )
        )
        reasons = [p["reason"] for p in result["penalties"]]
        self.assertIn("spread above 10% of premium", reasons)
        self.assertIn("theta burn above 10% of premium per hour", reasons)
        self.assertIn("high IV percentile (crush risk)", reasons)
        self.assertIn("expiry-day afternoon far-OTM strike", reasons)
        self.assertIn("scheduled event inside holding window", reasons)
        self.assertIn("strike more than 2 ATR away", reasons)
        self.assertLessEqual(result["score"], 100.0)
        self.assertTrue(result["verdict"].startswith("NO TRADE"))

    def test_lot_flag_shows_without_rounding_risk(self):
        result = assess(base(lot_size=65, risk_budget=5000.0))
        # 100 premium * 65 units = 6500 > 5000 budget
        self.assertEqual(result["lot_flag"], "Minimum lot exceeds risk budget")

    def test_lot_flag_absent_when_within_budget(self):
        result = assess(base(lot_size=65, risk_budget=10000.0))
        self.assertIsNone(result["lot_flag"])


if __name__ == "__main__":
    unittest.main()
