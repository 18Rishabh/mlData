import asyncio
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

from app.services.watch_log import WatchLog

IST = timezone(timedelta(hours=5, minutes=30))
T0 = datetime(2026, 11, 11, 10, 0, tzinfo=IST)


def chain(spot, ce=(119.0, 120.0), pe=(99.0, 100.0)):
    row = NS(strike=25000.0, ce_security_id="11", pe_security_id="22",
             ce_bid=ce[0], ce_ask=ce[1], pe_bid=pe[0], pe_ask=pe[1])
    return NS(spot=spot, expiry="2026-11-17", rows=[row])


def watch(signal):
    side = {"CE WATCH": "CE", "PE WATCH": "PE"}.get(signal)
    return {"signal": signal, "setup": {"trigger": 25010, "invalidation": 24980},
            "entry_risk": {"ratio": 0.4, "verdict": "NOT BLOCKED", "inputs": {"strike": 25000.0, "side": side}}}


class WatchLogTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.log = WatchLog(os.path.join(self.dir, "w.sqlite3"))

    def tearDown(self):
        for name in os.listdir(self.dir):
            os.remove(os.path.join(self.dir, name))
        os.rmdir(self.dir)

    def run_at(self, minutes, signal, spot, **kw):
        return asyncio.run(self.log.observe("NIFTY", watch(signal), chain(spot, **kw), T0 + timedelta(minutes=minutes)))

    def test_logs_first_watch_and_dedupes_for_30_minutes(self):
        self.assertTrue(self.run_at(0, "CE WATCH", 25000))
        self.assertFalse(self.run_at(1, "CE WATCH", 25001))
        self.assertTrue(self.run_at(2, "PE WATCH", 25002))      # other side is a new signal
        self.assertTrue(self.run_at(31, "CE WATCH", 25005))     # after 30 minutes
        self.assertFalse(self.run_at(32, "WAIT", 25005))
        sides = [e["side"] for e in self.log._events("NIFTY")]
        self.assertEqual(sorted(sides), ["CE", "CE", "PE"])

    def test_ce_outcomes_use_direction_and_bid_exit(self):
        self.run_at(0, "CE WATCH", 25000)
        self.run_at(15.5, "WAIT", 25030, ce=(130.0, 131.0))
        self.run_at(30.5, "WAIT", 24990, ce=(110.0, 111.0))
        outcome = self.log._events("NIFTY")[0]["outcomes"]
        self.assertEqual(outcome["15"]["index_move_points"], 30)
        self.assertEqual(outcome["15"]["option_bid_exit_per_unit"], 10.0)   # 130 bid - 120 entry ask
        self.assertEqual(outcome["30"]["index_move_points"], -10)
        self.assertEqual(outcome["30"]["option_bid_exit_per_unit"], -10.0)

    def test_pe_direction_is_inverted(self):
        self.run_at(0, "PE WATCH", 25000)
        self.run_at(15.2, "WAIT", 24960, pe=(115.0, 116.0))
        outcome = self.log._events("NIFTY")[0]["outcomes"]["15"]
        self.assertEqual(outcome["index_move_points"], 40)
        self.assertEqual(outcome["option_bid_exit_per_unit"], 15.0)

    def test_late_observation_is_missed_not_zero(self):
        self.run_at(0, "CE WATCH", 25000)
        self.run_at(18, "WAIT", 25030)        # more than 2 minutes after the 15-minute mark
        outcome = self.log._events("NIFTY")[0]["outcomes"]
        self.assertEqual(outcome["15"], {"status": "MISSED"})
        self.assertNotIn("30", outcome)
        self.run_at(120, "WAIT", 25000)       # long gap: 30-minute outcome closed as missed
        self.assertEqual(self.log._events("NIFTY")[0]["outcomes"]["30"], {"status": "MISSED"})

    def test_missing_bid_keeps_option_result_unknown(self):
        self.run_at(0, "CE WATCH", 25000)
        self.run_at(15.1, "WAIT", 25010, ce=(None, None))
        outcome = self.log._events("NIFTY")[0]["outcomes"]["15"]
        self.assertEqual(outcome["status"], "OK")
        self.assertIsNone(outcome["option_bid_exit_per_unit"])

    def test_summary_counts_and_labels_small_sample(self):
        self.run_at(0, "CE WATCH", 25000)
        self.run_at(15.1, "WAIT", 25020, ce=(125.0, 126.0))
        self.run_at(30.1, "WAIT", 25040, ce=(135.0, 136.0))
        summary = self.log.summarize("NIFTY")
        ce = summary["sides"]["CE"]
        self.assertEqual(ce["signals"], 1)
        self.assertEqual(ce["30m"]["measured"], 1)
        self.assertEqual(ce["30m"]["index_right_way_share"], 1.0)
        self.assertEqual(ce["30m"]["option_profit_share"], 1.0)
        self.assertEqual(ce["30m"]["median_option_result_pct"], 12.5)
        self.assertEqual(ce["sample_status"], "TOO_FEW")
        self.assertIsNone(summary["sides"]["PE"]["30m"]["index_right_way_share"])

    def test_observe_is_throttled_per_symbol(self):
        self.run_at(0, "WAIT", 25000)
        self.assertFalse(self.run_at(0.1, "CE WATCH", 25000))   # within 10 s of the last call
        self.assertTrue(self.run_at(0.2, "CE WATCH", 25000))


if __name__ == "__main__":
    unittest.main()
