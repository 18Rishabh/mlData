import unittest
from datetime import date

from app.services.options_exercise import compare_policies, exercise_net, square_off_net


class ExerciseTests(unittest.TestCase):
    def test_exercise_net_deducts_stt_and_brokerage_with_gst(self):
        # intrinsic 50, qty 65, after 1 Apr 2026: gross 3250, STT 0.15% = 4.875, brokerage 20, GST 3.6
        out = exercise_net(50, 65, date(2026, 5, 1))
        self.assertAlmostEqual(out["gross"], 3250.0, places=2)
        self.assertAlmostEqual(out["stt"], 4.875, delta=0.01)  # rounded to paise
        self.assertAlmostEqual(out["net"], 3250 - 4.875 - 20 - 3.6, delta=0.01)  # rounded to paise
        self.assertFalse(out["settlement_charges_modelled"])

    def test_exercise_stt_uses_pre_april_rate(self):
        out = exercise_net(50, 65, date(2026, 3, 1))
        self.assertAlmostEqual(out["stt"], 0.0013 * 50 * 65, delta=0.01)

    def test_out_of_the_money_expires_worthless_with_no_charges(self):
        out = exercise_net(0, 65, date(2026, 5, 1))
        self.assertEqual(out["net"], 0.0)
        self.assertEqual(out["stt"], 0.0)
        self.assertEqual(out["brokerage"], 0.0)

    def test_square_off_net_is_premium_less_sell_charges(self):
        net = square_off_net(60, 65, date(2026, 5, 1))
        gross = 60 * 65
        # sell charges for 3900 turnover are roughly 31 rupees (brokerage 20 + GST + STT + exchange + SEBI)
        self.assertGreater(net, gross - 40)
        self.assertLess(net, gross)

    def test_compare_prefers_square_off_when_time_value_remains(self):
        out = compare_policies(50, 60, 65, date(2026, 5, 1))
        self.assertEqual(out["better"], "SQUARE_OFF")
        self.assertGreater(out["square_off_net"], out["exercise_net"])
        self.assertTrue(out["exercise_is_lower_bound"])

    def test_compare_prefers_exercise_only_when_it_pays_more(self):
        # Premium below intrinsic (illiquid close): exercising can pay more than the sale.
        out = compare_policies(50, 30, 65, date(2026, 5, 1))
        self.assertEqual(out["better"], "EXERCISE")

    def test_invalid_inputs_return_none_not_zero(self):
        d = date(2026, 5, 1)
        self.assertIsNone(exercise_net(-1, 65, d))
        self.assertIsNone(exercise_net(50, 0, d))
        self.assertIsNone(exercise_net(float("nan"), 65, d))
        self.assertIsNone(exercise_net(True, 65, d))
        self.assertIsNone(exercise_net(50, 65, d, brokerage=-5))
        self.assertIsNone(square_off_net(0, 65, d))
        self.assertIsNone(compare_policies(50, None, 65, d))


if __name__ == "__main__":
    unittest.main()
