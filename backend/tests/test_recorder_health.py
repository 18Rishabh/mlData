import asyncio
from datetime import timedelta
from pathlib import Path
import tempfile
import unittest

from app.models.schemas import OptionChainResponse, OptionRow
from app.services.history_store import SnapshotStore
from app.services.market_data import utcnow
from app.services.recorder_health import recorder_health


def chain(symbol, received_at, bid=10.0):
    rows = [OptionRow(strike=24000, ce_bid=bid, ce_ask=11.0, pe_bid=None, pe_ask=None),
            OptionRow(strike=24050, ce_bid=bid, ce_ask=11.0, pe_bid=bid, pe_ask=11.0)]
    return OptionChainResponse(symbol=symbol, expiry="2026-12-29", spot=24010.0,
                               rows=rows, received_at=received_at)


class RecorderHealthTests(unittest.TestCase):
    def test_no_store_file_is_reported_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = recorder_health(Path(tmp) / "missing.sqlite3", utcnow())
            self.assertEqual(result["status"], "no_store")
            self.assertFalse((Path(tmp) / "missing.sqlite3").exists())

    def test_recording_stale_and_null_rates(self):
        async def run(tmp):
            store = SnapshotStore(Path(tmp) / "history.sqlite3")
            await store.open()
            now = utcnow()
            await store.record("dhan", chain("NIFTY", now - timedelta(seconds=30)))
            await store.record("dhan", chain("BANKNIFTY", now - timedelta(minutes=10)))
            return store.path, now

        with tempfile.TemporaryDirectory() as tmp:
            db_path, now = asyncio.run(run(tmp))
            result = recorder_health(db_path, now + timedelta(seconds=30))
            by_symbol = {item["symbol"]: item for item in result["symbols"]}
            self.assertEqual(by_symbol["NIFTY"]["status"], "recording")
            self.assertEqual(by_symbol["BANKNIFTY"]["status"], "stale")
            self.assertEqual(result["status"], "partial")
            # Two strikes x four price fields; pe_bid and pe_ask are null on the first strike.
            self.assertEqual(by_symbol["NIFTY"]["latest_bid_ask_null_rate"], 0.25)
            self.assertEqual(by_symbol["NIFTY"]["snapshots_today"], 1)
            self.assertNotIn("payload", str(result))

    def test_empty_day_reports_no_rows(self):
        async def run(tmp):
            store = SnapshotStore(Path(tmp) / "history.sqlite3")
            await store.open()
            return store.path

        with tempfile.TemporaryDirectory() as tmp:
            db_path = asyncio.run(run(tmp))
            result = recorder_health(db_path, utcnow(), day_ist="2001-01-01")
            self.assertEqual(result["status"], "no_rows_today")
            self.assertEqual(result["symbols"], [])


if __name__ == "__main__":
    unittest.main()
