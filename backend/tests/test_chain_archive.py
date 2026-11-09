import asyncio
from datetime import timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest

from app.models.schemas import OptionChainResponse, OptionRow, Greeks
from app.services.chain_archive import archive_day, flatten_chain
from app.services.history_store import SnapshotStore
from app.services.market_data import IST, utcnow

DAY_START = __import__("datetime").datetime(2026, 9, 18, 10, 0, tzinfo=IST)


def chain(received_at, strikes=(24000, 24050)):
    rows = [
        OptionRow(strike=s, ce_bid=10.5, ce_ask=11.0, ce_oi=100, ce_greeks=Greeks(delta=0.5),
                  pe_bid=None, pe_ask=None, pe_oi=None)
        for s in strikes
    ]
    return OptionChainResponse(symbol="NIFTY", expiry="2026-09-22", spot=24010.0,
                               rows=rows, received_at=received_at)


class RetentionTests(unittest.TestCase):
    def test_default_keeps_old_chains(self):
        async def run():
            with tempfile.TemporaryDirectory() as tmp:
                store = SnapshotStore(Path(tmp) / "history.sqlite3")
                await store.open()
                old = utcnow() - timedelta(days=60)
                await store.record("dhan", chain(old))
                await store.record("dhan", chain(utcnow()))
                db = sqlite3.connect(store.path)
                count = db.execute("SELECT COUNT(*) FROM chain_snapshots").fetchone()[0]
                db.close()
                self.assertEqual(count, 2)
        asyncio.run(run())

    def test_explicit_retention_prunes_old_chains(self):
        async def run():
            with tempfile.TemporaryDirectory() as tmp:
                store = SnapshotStore(Path(tmp) / "history.sqlite3", retention_days=30)
                await store.open()
                await store.record("dhan", chain(utcnow() - timedelta(days=60)))
                await store.record("dhan", chain(utcnow()))
                db = sqlite3.connect(store.path)
                count = db.execute("SELECT COUNT(*) FROM chain_snapshots").fetchone()[0]
                db.close()
                self.assertEqual(count, 1)
        asyncio.run(run())

    def test_rejects_non_positive_retention(self):
        with self.assertRaises(ValueError):
            SnapshotStore("unused.sqlite3", retention_days=0)


class ArchiveTests(unittest.TestCase):
    def test_flatten_keeps_missing_values_null(self):
        model = chain(DAY_START)
        rows = flatten_chain(model.model_dump(mode="json"), "dhan", "2026-09-18T04:30:00Z")
        self.assertEqual(len(rows), 4)  # two strikes, CE and PE each
        ce = [r for r in rows if r["side"] == "CE"][0]
        pe = [r for r in rows if r["side"] == "PE"][0]
        self.assertEqual(ce["bid"], 10.5)
        self.assertEqual(ce["delta"], 0.5)
        self.assertIsNone(pe["bid"])
        self.assertIsNone(pe["delta"])

    def test_archive_day_writes_readable_partitioned_parquet(self):
        try:
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest("pyarrow not installed")

        async def run(tmp):
            store = SnapshotStore(Path(tmp) / "history.sqlite3")
            await store.open()
            await store.record("dhan", chain(DAY_START))
            await store.record("dhan", chain(DAY_START + timedelta(minutes=1)))
            return store.path

        with tempfile.TemporaryDirectory() as tmp:
            db_path = asyncio.run(run(tmp))
            out = Path(tmp) / "archive"
            summary = archive_day(db_path, out, "2026-09-18")
            self.assertEqual(summary, {"day": "2026-09-18", "files": 1, "rows": 8})
            files = list(out.rglob("part.parquet"))
            self.assertEqual(len(files), 1)
            self.assertIn("underlying=NIFTY", str(files[0]))
            table = pq.read_table(files[0]).to_pylist()
            self.assertEqual(len(table), 8)
            pe_missing = [r for r in table if r["side"] == "PE"][0]
            self.assertIsNone(pe_missing["bid"])

            # Re-running the export replaces the partition, it does not duplicate rows.
            again = archive_day(db_path, out, "2026-09-18")
            self.assertEqual(again["rows"], 8)
            self.assertEqual(len(list(out.rglob("part.parquet"))), 1)


if __name__ == "__main__":
    unittest.main()
