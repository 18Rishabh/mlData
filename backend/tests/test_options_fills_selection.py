import unittest
from datetime import date, datetime, time, timedelta, timezone

from app.services.options_fills import fill_prices, synthetic_fill
from app.services.options_selection import select_expiry, select_strike

IST = timezone(timedelta(hours=5, minutes=30))


def ist(y, m, d, hh=10, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


class FillTests(unittest.TestCase):
    def test_buy_at_ask_sell_at_bid_rounded_against_trader(self):
        buy = fill_prices(100.00, 100.52, "BUY")
        sell = fill_prices(100.00, 100.52, "SELL")
        self.assertEqual(buy["fill"], 100.55)   # ask 100.52 rounds up to tick
        self.assertEqual(sell["fill"], 100.00)  # bid 100.00 rounds down to tick
        self.assertEqual(buy["spread_source"], "quote")

    def test_mid_is_reported_as_optimistic_reference(self):
        out = fill_prices(100.00, 102.00, "BUY")
        self.assertEqual(out["mid"], 101.00)

    def test_missing_or_crossed_quotes_are_none_not_zero(self):
        self.assertIsNone(fill_prices(None, 100, "BUY"))
        self.assertIsNone(fill_prices(100, None, "SELL"))
        self.assertIsNone(fill_prices(0, 100, "BUY"))
        self.assertIsNone(fill_prices(101, 100, "BUY"))  # crossed
        self.assertIsNone(fill_prices(100, 101, "HOLD"))
        self.assertIsNone(fill_prices(True, 101, "BUY"))

    def test_modelled_fill_widens_far_otm_and_open_close(self):
        atm_mid = synthetic_fill(50.0, "BUY", 22500, 22500, time(11, 0))
        far = synthetic_fill(50.0, "BUY", 25000, 22500, time(11, 0))  # about 11% OTM
        open_ = synthetic_fill(50.0, "BUY", 22500, 22500, time(9, 20))
        self.assertEqual(atm_mid["spread_source"], "modelled")
        self.assertGreater(far["fill"], atm_mid["fill"])
        self.assertGreater(open_["fill"], atm_mid["fill"])
        self.assertEqual(far["multiplier"], 2.0)

    def test_modelled_sell_is_below_mid_and_buy_above(self):
        buy = synthetic_fill(50.0, "BUY", 22500, 22500, time(11, 0))
        sell = synthetic_fill(50.0, "SELL", 22500, 22500, time(11, 0))
        self.assertGreater(buy["fill"], 50.0)
        self.assertLess(sell["fill"], 50.0)

    def test_modelled_invalid_inputs_none(self):
        self.assertIsNone(synthetic_fill(0, "BUY", 22500, 22500, time(11, 0)))
        self.assertIsNone(synthetic_fill(50, "BUY", None, 22500, time(11, 0)))
        self.assertIsNone(synthetic_fill(50, "BUY", 22500, 0, time(11, 0)))
        self.assertIsNone(synthetic_fill(50, "BUY", 22500, 22500, time(11, 0), half_spread_pct=-1))


class SelectionTests(unittest.TestCase):
    EXPIRIES = ["2026-11-12", "2026-11-19", "2026-11-26"]

    def test_expiry_before_expiry_day_is_nearest_on_or_after(self):
        self.assertEqual(select_expiry(self.EXPIRIES, ist(2026, 11, 9)), "2026-11-12")

    def test_expiry_day_before_close_still_selects_that_expiry(self):
        self.assertEqual(select_expiry(self.EXPIRIES, ist(2026, 11, 12, 11, 0)), "2026-11-12")

    def test_expiry_day_after_close_rolls_to_next(self):
        self.assertEqual(select_expiry(self.EXPIRIES, ist(2026, 11, 12, 15, 45)), "2026-11-19")

    def test_after_last_expiry_is_none(self):
        self.assertIsNone(select_expiry(self.EXPIRIES, ist(2026, 12, 1)))

    def test_bad_inputs_none(self):
        self.assertIsNone(select_expiry(self.EXPIRIES, datetime(2026, 11, 9)))  # naive datetime
        self.assertIsNone(select_expiry(["bad"], ist(2026, 11, 9)))
        self.assertIsNone(select_expiry([], ist(2026, 11, 9)))

    def test_strike_nearest_with_tie_to_lower(self):
        out = select_strike([22400, 22500, 22600], 22550)
        self.assertEqual(out["strike"], 22500.0)  # tie at 50 points goes to lower strike
        self.assertEqual(select_strike([22400, 22500, 22600], 22540)["strike"], 22500.0)
        self.assertEqual(select_strike([22400, 22500, 22600], 22560)["strike"], 22600.0)

    def test_strike_drift_is_reported(self):
        out = select_strike([22400, 22500, 22600], 22470)
        self.assertEqual(out["strike"], 22500.0)
        self.assertAlmostEqual(out["distance_points"], 30.0)

    def test_strike_bad_inputs_none(self):
        self.assertIsNone(select_strike([], 22500))
        self.assertIsNone(select_strike([22500], 0))
        self.assertIsNone(select_strike([22500], None))


if __name__ == "__main__":
    unittest.main()
