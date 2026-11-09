import unittest

from app.services.tpo_profile import tpo_profile


def bar(hhmm, low, high):
    return {"time": f"2026-05-04T{hhmm}:00+05:30", "low": low, "high": high}


class TpoProfileTests(unittest.TestCase):
    def test_each_bracket_counts_once_per_price_bin(self):
        # Two bars in the same 30-minute bracket covering the same price must count once.
        bars = [bar("09:15", 100, 101), bar("09:20", 100, 101)]
        out = tpo_profile(bars, bin_size=1.0)
        self.assertEqual(out["tpo_count"], 2)  # two bins (100, 101), one letter each
        self.assertEqual(out["profile"][0]["letters"], "A")

    def test_letters_follow_brackets(self):
        bars = [bar("09:15", 100, 100.5), bar("09:45", 100, 100.5), bar("10:15", 100, 100.5)]
        out = tpo_profile(bars, bin_size=0.5)
        self.assertEqual(out["profile"][0]["letters"], "ABC")
        self.assertEqual(out["brackets_used"], 3)

    def test_poc_is_bin_with_most_tpos(self):
        bars = [bar("09:15", 100, 101), bar("09:45", 101, 101.5), bar("10:15", 101, 101.5)]
        out = tpo_profile(bars, bin_size=0.5)
        self.assertEqual(out["poc"], 101.0)  # 101.0 is covered by all three brackets

    def test_poc_tie_goes_to_lower_price(self):
        bars = [bar("09:15", 100, 100.5), bar("09:45", 101, 101.5)]  # four bins, one TPO each
        out = tpo_profile(bars, bin_size=0.5)
        self.assertEqual(out["poc"], 100.0)


    def test_value_area_holds_about_70_percent(self):
        bars = [bar("09:15", 100, 100.5), bar("09:45", 100.5, 101), bar("10:15", 101, 101.5),
                bar("10:45", 101, 101.5), bar("11:15", 101.5, 102)]
        out = tpo_profile(bars, bin_size=0.5)
        self.assertGreaterEqual(out["value_area_share"], 0.70)
        self.assertLessEqual(out["value_area_low"], out["poc"])
        self.assertGreaterEqual(out["value_area_high"], out["poc"])

    def test_initial_balance_is_first_hour(self):
        bars = [bar("09:15", 100, 101), bar("09:45", 99, 100.5), bar("10:20", 98, 110)]
        out = tpo_profile(bars, bin_size=1.0)
        self.assertEqual(out["initial_balance"], {"high": 101.0, "low": 99.0})

    def test_initial_balance_is_none_without_two_brackets(self):
        out = tpo_profile([bar("09:15", 100, 101)], bin_size=1.0)
        self.assertIsNone(out["initial_balance"])

    def test_bad_bars_are_excluded_and_counted_not_zero(self):
        bars = [bar("09:15", 102, 101), {"time": None, "low": 100, "high": 101},
                bar("08:00", 100, 101), bar("09:20", 100, 101)]
        out = tpo_profile(bars, bin_size=1.0)
        self.assertEqual(out["excluded"], {"NO_TIME": 1, "BAD_RANGE": 1, "OUTSIDE_SESSION": 1})
        self.assertEqual(out["bars_used"], 1)

    def test_invalid_inputs_return_none(self):
        self.assertIsNone(tpo_profile([], bin_size=1.0))
        self.assertIsNone(tpo_profile([bar("09:15", 100, 101)], bin_size=0))
        self.assertIsNone(tpo_profile([bar("09:15", 100, 101)], bin_size=None))
        self.assertIsNone(tpo_profile([bar("08:00", 100, 101)], bin_size=1.0))


if __name__ == "__main__":
    unittest.main()
