import unittest
from datetime import date

from app.services.options_contract_terms import (
    banknifty_has_weekly, expiry_weekday, lot_size,
)
from app.services.options_costs import (
    exercise_stt, leg_cost, round_trip_cost, stt_exercise_rate, stt_sell_rate,
)


class CostTests(unittest.TestCase):
    def test_report_worked_example_round_trip(self):
        # Report: a Rs100-premium NIFTY lot of 65 costs about Rs63 round-trip.
        total = round_trip_cost(100, 100, 65, date(2026, 5, 1), date(2026, 5, 1), exchange="NSE")
        self.assertAlmostEqual(total, 62.61, delta=0.05)

    def test_stt_sell_rate_changes_on_1_april_2026(self):
        self.assertEqual(stt_sell_rate(date(2026, 3, 31)), 0.0010)
        self.assertEqual(stt_sell_rate(date(2026, 4, 1)), 0.0015)

    def test_exercise_stt_rate_changes_on_1_april_2026(self):
        self.assertEqual(stt_exercise_rate(date(2026, 3, 31)), 0.0013)
        self.assertEqual(stt_exercise_rate(date(2026, 4, 1)), 0.0015)

    def test_stt_applies_to_sell_only_and_stamp_to_buy_only(self):
        buy = leg_cost(100, 65, "BUY", date(2026, 5, 1))
        sell = leg_cost(100, 65, "SELL", date(2026, 5, 1))
        self.assertEqual(buy["stt"], 0.0)
        self.assertGreater(buy["stamp"], 0)
        self.assertEqual(sell["stamp"], 0.0)
        self.assertAlmostEqual(sell["stt"], 0.0015 * 6500, places=4)

    def test_exercise_stt_on_intrinsic(self):
        self.assertAlmostEqual(exercise_stt(50, 65, date(2026, 5, 1)), 0.0015 * 50 * 65, places=4)
        self.assertAlmostEqual(exercise_stt(50, 65, date(2026, 3, 1)), 0.0013 * 50 * 65, places=4)

    def test_invalid_inputs_return_none_not_zero(self):
        d = date(2026, 5, 1)
        self.assertIsNone(leg_cost(0, 65, "BUY", d))
        self.assertIsNone(leg_cost(-1, 65, "BUY", d))
        self.assertIsNone(leg_cost(100, 0, "BUY", d))
        self.assertIsNone(leg_cost(float("nan"), 65, "BUY", d))
        self.assertIsNone(leg_cost(True, 65, "BUY", d))
        self.assertIsNone(leg_cost(100, 65, "HOLD", d))
        self.assertIsNone(leg_cost(100, 65, "BUY", d, exchange="MCX"))
        self.assertIsNone(leg_cost(100, 65, "BUY", "2026-05-01"))
        self.assertIsNone(round_trip_cost(100, 100, 65, None, d))
        self.assertIsNone(exercise_stt(-1, 65, d))


class ContractTermTests(unittest.TestCase):
    def test_nifty_lot_size_boundaries(self):
        self.assertIsNone(lot_size("NIFTY", date(2024, 11, 19)))  # before first documented date
        self.assertEqual(lot_size("NIFTY", date(2024, 11, 20))["lot_size"], 75)
        self.assertEqual(lot_size("NIFTY", date(2026, 1, 5))["lot_size"], 75)
        self.assertEqual(lot_size("NIFTY", date(2026, 1, 6))["lot_size"], 65)

    def test_banknifty_lot_size_boundaries(self):
        self.assertEqual(lot_size("BANKNIFTY", date(2025, 4, 24))["lot_size"], 30)
        self.assertEqual(lot_size("BANKNIFTY", date(2025, 4, 25))["lot_size"], 35)
        self.assertEqual(lot_size("BANKNIFTY", date(2025, 12, 29))["lot_size"], 35)
        self.assertEqual(lot_size("BANKNIFTY", date(2025, 12, 30))["lot_size"], 30)

    def test_unknown_underlying_and_bad_date(self):
        self.assertIsNone(lot_size("FINNIFTY", date(2026, 1, 1)))
        self.assertIsNone(lot_size("NIFTY", "2026-01-01"))

    def test_expiry_weekday_regime_from_1_sep_2025(self):
        self.assertIsNone(expiry_weekday("NSE", date(2025, 8, 31)))
        self.assertEqual(expiry_weekday("NSE", date(2025, 9, 1))["weekday"], 1)  # Tuesday
        self.assertEqual(expiry_weekday("BSE", date(2025, 9, 1))["weekday"], 3)  # Thursday

    def test_banknifty_monthly_only_from_20_nov_2024(self):
        self.assertTrue(banknifty_has_weekly(date(2024, 11, 19)))
        self.assertFalse(banknifty_has_weekly(date(2024, 11, 20)))
        self.assertIsNone(banknifty_has_weekly("2024-11-20"))


if __name__ == "__main__":
    unittest.main()
