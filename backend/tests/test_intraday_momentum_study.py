import json
import os
import sqlite3
import tempfile
import unittest
import zlib
from datetime import datetime, timedelta, timezone

from app.services import intraday_momentum_study as study

IST = timezone(timedelta(hours=5, minutes=30))


def chain(spot, expiry, ce_gamma=0.001, pe_gamma=0.001, ce_oi=100, pe_oi=100, max_strike=None):
    rows = []
    for k in (22400.0, 22450.0, 22500.0, 22550.0, 22600.0):
        big = 10_000 if k == max_strike else 0
        rows.append({"strike": k, "ce_oi": ce_oi + big, "pe_oi": pe_oi,
                     "ce_greeks": {"gamma": ce_gamma}, "pe_greeks": {"gamma": pe_gamma}})
    return {"symbol": "NIFTY", "expiry": expiry, "spot": spot, "rows": rows}


def write_db(path, snapshots):
    con = sqlite3.connect(path)
    con.execute("create table chain_snapshots (id integer primary key, provider text, symbol text, expiry text,"
                " minute text, received_at text, payload blob)")
    for day, hhmm, payload in snapshots:
        stamp = datetime.fromisoformat(f"{day}T{hhmm}:00").replace(tzinfo=IST).astimezone(timezone.utc)
        con.execute("insert into chain_snapshots (provider,symbol,expiry,minute,received_at,payload) values (?,?,?,?,?,?)",
                    ("dhan", "NIFTY", payload["expiry"], stamp.isoformat(), stamp.isoformat(),
                     zlib.compress(json.dumps(payload).encode())))
    con.commit()
    con.close()


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = os.path.join(self.dir, "h.sqlite3")

    def tearDown(self):
        for name in os.listdir(self.dir):
            os.remove(os.path.join(self.dir, name))
        os.rmdir(self.dir)

    def test_momentum_returns_use_previous_close_1500_and_1529(self):
        exp = "2026-09-29"
        write_db(self.db, [
            ("2026-09-21", "15:29", chain(100.0, exp)),
            ("2026-09-22", "09:30", chain(100.0, exp)),
            ("2026-09-22", "15:00", chain(102.0, exp)),
            ("2026-09-22", "15:29", chain(103.02, exp)),
        ])
        days = study.load_snapshots(self.db, "NIFTY")
        records, skipped = study.momentum_days(days)
        self.assertEqual([s["reason"] for s in skipped], ["NO_PREVIOUS_CLOSE"])
        self.assertEqual(len(records), 1)
        self.assertAlmostEqual(records[0]["r_rest"], 0.02, places=9)
        self.assertAlmostEqual(records[0]["r_last"], 0.01, places=9)

    def test_missing_1500_is_skipped_not_zero(self):
        exp = "2026-09-29"
        write_db(self.db, [("2026-09-21", "15:29", chain(100.0, exp)), ("2026-09-22", "15:29", chain(101.0, exp))])
        records, skipped = study.momentum_days(study.load_snapshots(self.db, "NIFTY"))
        self.assertEqual(records, [])
        self.assertIn("NO_1500_OR_1529", [s["reason"] for s in skipped])

    def test_previous_session_must_reach_close(self):
        exp = "2026-09-29"
        write_db(self.db, [("2026-09-21", "11:00", chain(100.0, exp)), ("2026-09-22", "15:00", chain(101.0, exp)),
                           ("2026-09-22", "15:29", chain(101.5, exp))])
        records, skipped = study.momentum_days(study.load_snapshots(self.db, "NIFTY"))
        self.assertEqual(records, [])
        self.assertEqual(skipped[-1]["reason"], "NO_PREVIOUS_CLOSE")

    def test_gex_sign_models(self):
        c = chain(22500.0, "2026-09-29", ce_gamma=0.002, pe_gamma=0.001)
        us, used, missing = study.total_gex(c, "calls_positive")
        india, _, _ = study.total_gex(c, "writers_short_both")
        self.assertGreater(us, 0)
        self.assertLess(india, 0)
        self.assertEqual((used, missing), (10, 0))

    def test_gex_missing_gamma_is_counted_not_zero(self):
        c = chain(22500.0, "2026-09-29")
        c["rows"][0]["ce_greeks"] = {}
        c["rows"][1]["pe_oi"] = None
        _, used, missing = study.total_gex(c, "writers_short_both")
        self.assertEqual((used, missing), (8, 2))
        empty = {"spot": 1.0, "rows": [{"strike": 1.0}]}
        self.assertIsNone(study.total_gex(empty, "calls_positive")[0])

    def test_summary_counts_follow_direction(self):
        records = [{"r_rest": 0.01, "r_last": 0.001}, {"r_rest": -0.01, "r_last": -0.002},
                   {"r_rest": 0.01, "r_last": -0.001}, {"r_rest": 0.0, "r_last": 0.003}]
        s = study._summary(records)
        self.assertEqual(s["days"], 3)  # zero rest-of-day return is excluded
        self.assertAlmostEqual(s["same_direction_share"], 0.667, places=3)
        self.assertAlmostEqual(s["mean_follow_bp"], (10 + 20 - 10) / 3, places=2)
        self.assertEqual(study._summary([])["days"], 0)

    def test_report_marks_small_samples(self):
        r = study.momentum_report([{"r_rest": 0.01, "r_last": 0.001, "gex_calls_positive": -1.0,
                                    "gex_writers_short_both": -2.0}])
        self.assertEqual(r["sample_status"], "TOO_FEW_DAYS")
        self.assertEqual(r["us_convention_short_gamma"]["days"], 1)
        self.assertEqual(r["us_convention_long_gamma"]["days"], 0)

    def test_pin_uses_0930_max_oi_strike_and_flags_expiry(self):
        write_db(self.db, [
            ("2026-09-22", "09:30", chain(22480.0, "2026-09-22", max_strike=22500.0)),
            ("2026-09-22", "15:29", chain(22510.0, "2026-09-22", max_strike=22600.0)),
            ("2026-09-23", "09:30", chain(22480.0, "2026-09-29", max_strike=22400.0)),
            ("2026-09-23", "15:29", chain(22600.0, "2026-09-29")),
        ])
        records, skipped = study.pin_days(study.load_snapshots(self.db, "NIFTY"))
        self.assertEqual(skipped, [])
        first, second = records
        self.assertTrue(first["expiry_day"])
        self.assertEqual(first["max_oi_strike_0930"], 22500.0)  # 09:30 strike, not the later one
        self.assertAlmostEqual(first["distance_in_strike_steps"], 0.2)
        self.assertFalse(second["expiry_day"])
        self.assertAlmostEqual(second["distance_in_strike_steps"], 4.0)
        report = study.pin_report(records)
        self.assertEqual(report["expiry_days"]["within_one_step_share"], 1.0)
        self.assertEqual(report["sample_status"], "TOO_FEW_DAYS")

    def test_run_opens_read_only(self):
        write_db(self.db, [("2026-09-22", "09:30", chain(22480.0, "2026-09-22"))])
        before = os.path.getmtime(self.db)
        out = study.run(self.db, symbols=("NIFTY",))
        self.assertIn("NIFTY", out["symbols"])
        self.assertEqual(os.path.getmtime(self.db), before)


if __name__ == "__main__":
    unittest.main()
