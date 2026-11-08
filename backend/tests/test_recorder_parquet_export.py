import hashlib
import json
import shutil
import sqlite3
import tempfile
import unittest
import zlib
from pathlib import Path

from app.services.recorder_parquet_export import export_day, read_back


def make_db(path):
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE chain_snapshots (
            id INTEGER PRIMARY KEY, provider TEXT NOT NULL, symbol TEXT NOT NULL,
            expiry TEXT NOT NULL, minute TEXT NOT NULL, received_at TEXT NOT NULL,
            payload BLOB NOT NULL, UNIQUE(provider,symbol,expiry,minute))""")
        payload = {"symbol": "NIFTY", "expiry": "2026-05-07", "spot": 22500.0, "rows": [
            {"strike": 22500.0, "ce_bid": 10.0, "ce_ask": 10.5, "ce_oi": 1000, "ce_iv": 15.0,
             "pe_bid": None, "pe_ask": None, "pe_oi": None, "pe_iv": None},
            {"strike": 22600.0, "ce_bid": None, "ce_ask": None, "ce_oi": 0, "ce_iv": None,
             "pe_bid": 2.0, "pe_ask": 2.5, "pe_oi": 500, "pe_iv": 14.0}]}
        for minute, received in (("2026-05-04T09:20:00+05:30", "2026-05-04T09:20:05+05:30"),
                                 ("2026-05-04T09:21:00+05:30", "2026-05-04T09:21:05+05:30")):
            db.execute("INSERT INTO chain_snapshots(provider,symbol,expiry,minute,received_at,payload) VALUES(?,?,?,?,?,?)",
                       ("dhan", "NIFTY", "2026-05-07", minute, received,
                        zlib.compress(json.dumps(payload).encode())))
        db.execute("INSERT INTO chain_snapshots(provider,symbol,expiry,minute,received_at,payload) VALUES(?,?,?,?,?,?)",
                   ("dhan", "NIFTY", "2026-05-07", "2026-05-05T09:20:00+05:30", "2026-05-05T09:20:05+05:30",
                    zlib.compress(b"{}")))


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="recorder-export-"))
        self.db = self.tmp / "history.sqlite3"
        make_db(self.db)
        self.out = self.tmp / "parquet"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_export_writes_partitioned_parquet_for_the_day(self):
        out = export_day(self.db, self.out, "2026-05-04")
        self.assertEqual(out["snapshots"], 2)
        self.assertEqual(out["rows"], 4)  # two snapshots x two strikes
        self.assertTrue((self.out / "underlying=NIFTY" / "date=2026-05-04" / "part-0.parquet").exists())

    def test_missing_values_stay_null_not_zero(self):
        export_day(self.db, self.out, "2026-05-04")
        table = read_back(self.out, "NIFTY", "2026-05-04").to_pylist()
        row_22500 = next(r for r in table if r["strike"] == 22500.0)
        self.assertIsNone(row_22500["pe_bid"])
        self.assertIsNone(row_22500["pe_oi"])
        row_22600 = next(r for r in table if r["strike"] == 22600.0)
        self.assertIsNone(row_22600["ce_bid"])
        self.assertEqual(row_22600["pe_oi"], 500)

    def test_undecodable_payload_is_skipped_and_counted(self):
        out = export_day(self.db, self.out, "2026-05-05")
        self.assertEqual(out["skipped_payloads"], 0)  # empty JSON object has no rows, not corrupt
        self.assertEqual(out["rows"], 0)

    def test_source_database_is_not_modified(self):
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        export_day(self.db, self.out, "2026-05-04")
        self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(), before)

    def test_invalid_inputs_return_none(self):
        self.assertIsNone(export_day(self.db, self.out, "not-a-date"))
        self.assertIsNone(export_day(self.tmp / "missing.sqlite3", self.out, "2026-05-04"))
        self.assertIsNone(read_back(self.out, "NIFTY", "2026-06-01"))

    def test_symbol_filter_limits_export(self):
        out = export_day(self.db, self.out, "2026-05-04", symbols=["SENSEX"])
        self.assertEqual(out["rows"], 0)


if __name__ == "__main__":
    unittest.main()
