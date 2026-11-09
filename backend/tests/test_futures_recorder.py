import asyncio
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from app.services import futures_recorder as fr

IST = timezone(timedelta(hours=5, minutes=30))
# Tuesday 2026-11-10 10:00:00 IST
T0 = datetime(2026, 11, 10, 10, 0, tzinfo=IST).timestamp()


def record(symbol, sid, expiry, instrument="FUTIDX", exchange="NSE"):
    return {"symbol": symbol, "security_id": sid, "expiry": expiry, "instrument": instrument,
            "exchange": exchange, "lot_size": 75}


RECORDS = {
    "1": record("NIFTY", "1", "2026-11-24"), "2": record("NIFTY", "2", "2026-12-29"),
    "3": record("NIFTY", "3", "2027-01-26"), "4": record("NIFTY", "4", "2026-10-27"),
    "5": record("BANKNIFTY", "5", "2026-11-24"), "6": record("NIFTY", "6", "2026-11-24", instrument="OPTIDX"),
    "7": record("SENSEX", "7", "2026-11-26", exchange="BSE"),
}


def packet(sid, price, volume, offset, oi=1000, depth=True):
    row = {"segment": 2, "security_id": sid, "price": price, "trade_epoch": T0 + offset, "volume": volume, "oi": oi}
    if depth:
        row["depth"] = [{"bid": price - 0.5, "ask": price + 0.5, "bid_quantity": 100, "ask_quantity": 50}] * 5
    return row


class SelectTests(unittest.TestCase):
    def test_picks_two_nearest_unexpired_futures_per_symbol(self):
        chosen = fr.select_futures(RECORDS, "2026-11-10")
        self.assertEqual([c["security_id"] for c in chosen["NIFTY"]], ["1", "2"])
        self.assertEqual([c["rank"] for c in chosen["NIFTY"]], [0, 1])
        self.assertEqual([c["security_id"] for c in chosen["BANKNIFTY"]], ["5"])
        self.assertNotIn("SENSEX", chosen)

    def test_expiry_day_still_selects_expiring_contract(self):
        self.assertEqual(fr.select_futures(RECORDS, "2026-11-24")["NIFTY"][0]["security_id"], "1")

    def test_ambiguous_expiry_stops_selection(self):
        records = dict(RECORDS, x=record("NIFTY", "99", "2026-11-24"))
        self.assertEqual(fr.select_futures(records, "2026-11-10")["NIFTY"], [])


class AggregatorTests(unittest.TestCase):
    def setUp(self):
        self.agg = fr.MinuteAggregator()
        self.agg.set_contracts(fr.select_futures(RECORDS, "2026-11-10"))

    def test_first_minute_volume_is_incomplete_not_zero(self):
        self.agg.add(packet("1", 100.0, 5000, 1))
        self.agg.add(packet("1", 101.0, 5100, 10))
        rows = self.agg.drain(T0 + 61)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["volume_complete"], 0)
        self.assertIsNone(rows[0]["volume"])
        self.assertIsNone(rows[0]["buy_volume_est"])
        self.assertEqual((rows[0]["open"], rows[0]["high"], rows[0]["close"]), (100.0, 101.0, 101.0))

    def test_tick_rule_classifies_volume_changes(self):
        self.agg.add(packet("1", 100.0, 5000, 1))
        self.agg.drain(T0 + 61)
        self.agg.add(packet("1", 101.0, 5100, 61))   # uptick: +100 buy
        self.agg.add(packet("1", 101.0, 5130, 62))   # same price: inherits up, +30 buy
        self.agg.add(packet("1", 100.5, 5200, 63))   # downtick: +70 sell
        row = self.agg.drain(T0 + 121)[0]
        self.assertEqual(row["volume_complete"], 1)
        self.assertEqual(row["volume"], 200)
        self.assertEqual((row["buy_volume_est"], row["sell_volume_est"], row["unclassified_volume"]), (130, 70, 0))
        self.assertEqual((row["best_bid"], row["best_ask"], row["bid_qty_5"], row["ask_qty_5"]), (100.0, 101.0, 500, 250))
        self.assertEqual(row["minute"], "2026-11-10T10:01:00+05:30")

    def test_volume_reset_marks_minute_incomplete(self):
        self.agg.add(packet("1", 100.0, 5000, 1))
        self.agg.drain(T0 + 61)
        self.agg.add(packet("1", 100.0, 10, 61))
        self.assertEqual(self.agg.drain(T0 + 121)[0]["volume_complete"], 0)

    def test_current_minute_is_not_drained(self):
        self.agg.add(packet("1", 100.0, 5000, 70))
        self.assertEqual(self.agg.drain(T0 + 100), [])
        self.assertEqual(len(self.agg.drain(T0 + 121)), 1)

    def test_ignores_unknown_contract_wrong_segment_and_out_of_session(self):
        self.assertFalse(self.agg.add(packet("6", 100.0, 1, 1)))
        self.assertFalse(self.agg.add(dict(packet("1", 100.0, 1, 1), segment=8)))
        evening = datetime(2026, 11, 10, 15, 45, tzinfo=IST).timestamp() - T0
        self.assertFalse(self.agg.add(packet("1", 100.0, 1, evening)))
        saturday = datetime(2026, 11, 14, 10, 0, tzinfo=IST).timestamp() - T0
        self.assertFalse(self.agg.add(packet("1", 100.0, 1, saturday)))

    def test_missing_or_crossed_depth_is_null(self):
        self.agg.add(packet("1", 100.0, 5000, 1, depth=False))
        row = self.agg.drain(T0 + 61)[0]
        self.assertIsNone(row["best_bid"])
        self.assertIsNone(row["bid_qty_5"])


class StoreAndRecorderTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "f.sqlite3")

    def tearDown(self):
        for name in os.listdir(self.dir):
            os.remove(os.path.join(self.dir, name))
        os.rmdir(self.dir)

    def test_write_is_idempotent_and_summarised(self):
        agg = fr.MinuteAggregator()
        agg.set_contracts(fr.select_futures(RECORDS, "2026-11-10"))
        agg.add(packet("1", 100.0, 5000, 1))
        rows = agg.drain(T0 + 61)
        store = fr.FuturesStore(self.path)
        self.assertEqual(store.write(rows), 1)
        self.assertEqual(store.write(rows), 0)
        summary = store.day_summary("2026-11-10")
        self.assertEqual(summary[0]["minutes"], 1)
        self.assertEqual(summary[0]["minutes_volume_complete"], 0)

    def test_refresh_sets_stream_targets_and_status(self):
        class Stream:
            futures = set()

        async def load():
            return RECORDS

        async def scenario():
            stream = Stream()
            rec = fr.FuturesRecorder(self.path, stream, load)
            await rec.refresh_contracts("2026-11-10")
            self.assertEqual(stream.futures, {(2, "1"), (2, "2"), (2, "5")})
            rec.on_row((2, "1"), packet("1", 100.0, 5000, 1))
            await rec.flush(datetime.fromtimestamp(T0 + 61, tz=IST))
            status = await rec.status("2026-11-10")
            self.assertEqual(status["recorded"][0]["minutes"], 1)
            self.assertEqual(len(status["contracts"]), 3)
        asyncio.run(scenario())

    def test_refresh_without_futures_raises(self):
        async def load():
            return {}

        class Stream:
            futures = set()
        with self.assertRaises(ValueError):
            asyncio.run(fr.FuturesRecorder(self.path, Stream(), load).refresh_contracts("2026-11-10"))


class StreamListenerTests(unittest.TestCase):
    def test_futures_join_stream_targets(self):
        from app.services.dhan_stream import DhanShadowStream
        stream = DhanShadowStream(auth=None, client_id="x", indices=["13"])
        stream.futures = {(2, "1")}
        self.assertIn((2, "1"), stream.targets())
        self.assertIn((0, "13"), stream.targets())


if __name__ == "__main__":
    unittest.main()
