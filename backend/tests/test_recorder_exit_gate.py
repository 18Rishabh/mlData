import unittest

from app.services.recorder_exit_gate import CLEAN_SESSIONS_REQUIRED, evaluate_day, exit_gate


def item(symbol="NIFTY", snapshots=375, minutes=375, gaps=0, longest=60.0):
    return {"symbol": symbol, "snapshots_today": snapshots, "distinct_minutes_today": minutes,
            "feed_gaps_over_150s": gaps, "longest_gap_seconds": longest}


def day(name, symbols=None, regular=True):
    return {"day": name, "regular_session": regular,
            "symbols": symbols if symbols is not None else [item("NIFTY"), item("SENSEX")]}


class ExitGateTests(unittest.TestCase):
    def test_five_clean_regular_days_pass(self):
        reports = [day(f"2026-11-{d:02d}") for d in (9, 11, 12, 13, 16)]
        out = exit_gate(reports)
        self.assertEqual(out["gate"], "PASS")
        self.assertEqual(out["clean_sessions"], CLEAN_SESSIONS_REQUIRED)

    def test_four_clean_days_is_pending(self):
        reports = [day(f"2026-11-{d:02d}") for d in (9, 11, 12, 13)]
        out = exit_gate(reports)
        self.assertEqual(out["gate"], "PENDING")
        self.assertEqual(out["clean_sessions"], 4)

    def test_non_regular_day_does_not_count(self):
        reports = [day(f"2026-11-{d:02d}") for d in (9, 11, 12, 13)] + [day("2026-11-08", regular=False)]
        out = exit_gate(reports)
        self.assertEqual(out["gate"], "PENDING")
        self.assertEqual(out["days"][-1]["reason"], "NOT_REGULAR_SESSION")

    def test_feed_gap_makes_day_unclean(self):
        bad = day("2026-11-10", [item("NIFTY", gaps=1, longest=400.0)])
        out = evaluate_day(bad)
        self.assertFalse(out["clean"])
        self.assertEqual(out["symbols"]["NIFTY"], ["FEED_GAP"])

    def test_too_few_minutes_is_unclean(self):
        out = evaluate_day(day("2026-11-10", [item("NIFTY", minutes=200)]))
        self.assertFalse(out["clean"])
        self.assertEqual(out["symbols"]["NIFTY"], ["TOO_FEW_MINUTES"])

    def test_one_bad_symbol_makes_the_whole_day_unclean(self):
        out = evaluate_day(day("2026-11-10", [item("NIFTY"), item("SENSEX", snapshots=0, minutes=0)]))
        self.assertFalse(out["clean"])
        self.assertEqual(out["symbols"]["SENSEX"], ["NO_SNAPSHOTS", "TOO_FEW_MINUTES"])

    def test_missing_gap_fields_are_unknown_not_clean(self):
        out = evaluate_day(day("2026-11-10", [{"symbol": "NIFTY", "snapshots_today": 375,
                                               "distinct_minutes_today": 375}]))
        self.assertFalse(out["clean"])
        self.assertEqual(out["symbols"]["NIFTY"], ["GAP_UNKNOWN"])

    def test_no_symbols_is_unclean(self):
        out = evaluate_day(day("2026-11-10", []))
        self.assertFalse(out["clean"])
        self.assertEqual(out["reason"], "NO_SYMBOLS")

    def test_null_rate_is_reported_as_not_evaluated(self):
        out = exit_gate([day("2026-11-09")])
        self.assertIn("bid_ask_null_rate_per_day", out["not_evaluated"])

    def test_invalid_input_returns_none(self):
        self.assertIsNone(exit_gate({"day": "2026-11-09"}))


if __name__ == "__main__":
    unittest.main()
