import json
import sqlite3
import tempfile
import unittest
import zlib
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.recorder_daily_report import build_report


class RecorderDailyReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "history.sqlite3"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE chain_snapshots (
                id INTEGER PRIMARY KEY, provider TEXT NOT NULL, symbol TEXT NOT NULL,
                expiry TEXT NOT NULL, minute TEXT NOT NULL, received_at TEXT NOT NULL,
                payload BLOB NOT NULL, UNIQUE(provider,symbol,expiry,minute))""")

    def tearDown(self):
        self.tmp.cleanup()

    def insert(self, symbol, start_utc, minutes_offsets, bid_ask_null=False):
        payload_row = {"ce_bid": None if bid_ask_null else 1.0, "ce_ask": 1.0, "pe_bid": 1.0, "pe_ask": 1.0}
        blob = zlib.compress(json.dumps({"rows": [payload_row]}).encode())
        with closing(sqlite3.connect(self.path)) as db, db:
            for offset in minutes_offsets:
                stamp = (start_utc + timedelta(minutes=offset)).replace(second=0, microsecond=0)
                db.execute(
                    "INSERT INTO chain_snapshots(provider,symbol,expiry,minute,received_at,payload) VALUES(?,?,?,?,?,?)",
                    ("dhan", symbol, "2026-11-12", stamp.isoformat(), stamp.isoformat(), blob))

    def test_counts_and_gaps_per_index(self):
        # 09:30 IST = 04:00 UTC on Monday 9 Nov 2026
        start = datetime(2026, 11, 9, 4, 0, tzinfo=timezone.utc)
        offsets = list(range(0, 20)) + list(range(30, 40))  # one 10-minute gap
        self.insert("NIFTY", start, offsets)
        self.insert("SENSEX", start, range(0, 5), bid_ask_null=True)
        now = datetime(2026, 11, 9, 10, 0, tzinfo=timezone.utc)

        report = build_report(self.path, "2026-11-09", now=now)

        by_symbol = {s["symbol"]: s for s in report["symbols"]}
        self.assertEqual(by_symbol["NIFTY"]["snapshots_today"], 30)
        self.assertEqual(by_symbol["NIFTY"]["feed_gaps_over_150s"], 1)
        self.assertEqual(by_symbol["NIFTY"]["longest_gap_seconds"], 660.0)
        self.assertEqual(by_symbol["NIFTY"]["latest_bid_ask_null_rate"], 0.0)
        self.assertEqual(by_symbol["SENSEX"]["feed_gaps_over_150s"], 0)
        # A null bid is reported as a rate, not as a zero price.
        self.assertEqual(by_symbol["SENSEX"]["latest_bid_ask_null_rate"], 0.25)

    def test_empty_day_reports_no_rows(self):
        report = build_report(self.path, "2026-11-10", now=datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(report["status"], "no_rows_today")
        self.assertEqual(report["symbols"], [])


if __name__ == "__main__":
    unittest.main()
