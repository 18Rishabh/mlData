import tempfile
from pathlib import Path
from datetime import datetime, timedelta
from types import SimpleNamespace
import unittest

from app.models.schemas import Candle, HistoryInputs, ReferenceLevel, OptionChainResponse, OptionRow
from app.services.market_data import IST, ProviderError, utcnow
from app.services.structure_engine import aggregate, wilder_ranges, reference_levels, breakout_events, price_zones
from app.services.history_engine import build_history, compare_archives
from app.services.history_store import SnapshotStore
from app.services.dhan_provider import DhanProvider

START=datetime(2026,9,18,9,15,tzinfo=IST)
def bars(n,step=1):
    return [Candle(time=START+timedelta(minutes=i*step),open=100+i,high=102+i,low=99+i,close=101+i) for i in range(n)]

class StructureTests(unittest.TestCase):
    def test_anchored_closed_complete_bins(self):
        source=bars(16)
        result=aggregate(source,5,START+timedelta(minutes=14))
        self.assertEqual(len(result),2)
        self.assertEqual(result[0].time,START)
        self.assertEqual(result[0].close,105)
        self.assertIsNone(result[0].volume)
        del source[2]
        self.assertEqual(len(aggregate(source,5,START+timedelta(minutes=16))),2)
        self.assertEqual(aggregate(source,15,START+timedelta(minutes=16)),[])

    def test_wilder_direction_and_warmup(self):
        atr,adx,p,m=wilder_ranges(bars(40))
        self.assertEqual(atr,3)
        self.assertEqual(adx,100)
        self.assertAlmostEqual(p,100/3,places=2)
        self.assertEqual(m,0)
        self.assertIsNone(wilder_ranges(bars(14))[0])
        flat=[b.model_copy(update=dict(open=100,high=100,low=100,close=100)) for b in bars(40)]
        self.assertEqual(wilder_ranges(flat),(0,0,0,0))

    def test_opening_range_no_lookahead(self):
        inputs=SimpleNamespace(candles=bars(15),daily_candles=[])
        self.assertEqual(reference_levels(inputs,START+timedelta(minutes=14)),[])
        levels=reference_levels(inputs,START+timedelta(minutes=15))
        self.assertEqual(len(levels),2)
        self.assertEqual(breakout_events(aggregate(inputs.candles,5,START+timedelta(minutes=15)),levels,1,START+timedelta(minutes=15)),[])

    def test_breakout_states(self):
        level=ReferenceLevel(name="High",price=100,kind="resistance",available_at=START)
        first=Candle(time=START,open=99,high=102,low=98,close=101)
        second=first.model_copy(update={"time":START+timedelta(minutes=5),"close":102})
        now=START+timedelta(minutes=10)
        self.assertEqual(breakout_events([first],[level],1,now)[0].state,"BREAKOUT CANDIDATE")
        self.assertEqual(breakout_events([first,second],[level],1,now)[0].state,"FOLLOW-THROUGH")
        second=second.model_copy(update={"close":99})
        self.assertEqual(breakout_events([first,second],[level],1,now)[0].state,"FAILED BREAKOUT")
        self.assertEqual(breakout_events([second],[level],1,now)[0].state,"WICK REJECTION")

    def test_pivot_needs_two_right_bars_and_invalidates(self):
        source=[b.model_copy(update={"open":105,"high":110,"low":100,"close":105}) for b in bars(20,5)]
        source[17]=source[17].model_copy(update={"low":95})
        self.assertEqual(price_zones(source[:19]),[])
        self.assertEqual(len(price_zones(source)),1)
        source.append(source[-1].model_copy(update={"time":source[-1].time+timedelta(minutes=5),"low":90,"close":94}))
        self.assertEqual(price_zones(source),[])

    def test_seven_completed_sessions_and_baseline(self):
        dates=[3,4,7,8,9,10,11,14,16,17]
        source=[Candle(time=START.replace(day=day),open=99,high=111,low=98,close=100+i) for i,day in enumerate(dates)]
        source.append(Candle(time=START,open=110,high=112,low=109,close=111))
        result=build_history("SENSEX","dhan",HistoryInputs(daily=source),START)
        self.assertEqual(len(result.days),7)
        self.assertEqual(result.start_date,"2026-09-08")
        self.assertEqual(result.end_date,"2026-09-17")
        self.assertEqual(result.baseline_date,"2026-09-07")
        self.assertEqual(result.days[-1].status,"COMPLETED SESSION")
        self.assertNotIn("2026-09-15",[d.date for d in result.days])
        self.assertNotIn("2026-09-18",[d.date for d in result.days])

    def test_missing_history_is_not_filled_with_weekdays(self):
        result=build_history("NIFTY","dhan",HistoryInputs(daily=[]),START)
        self.assertEqual(result.days,[])
        self.assertTrue(result.issues)

    def test_expiry_roll_is_not_compared(self):
        first={"received_at":START.isoformat(),"expiry":"2026-09-22","rows":[{"strike":100,"ce_oi":10,"pe_oi":20}]}
        last={**first,"received_at":(START+timedelta(days=1)).isoformat(),"expiry":"2026-09-29"}
        self.assertEqual(compare_archives([first,last])["status"],"expiry_changed")
        last={**last,"expiry":first["expiry"],"rows":[{"strike":100,"ce_oi":15,"pe_oi":None},{"strike":101,"ce_oi":99}]}
        result=compare_archives([first,last])
        self.assertEqual(result["ce_matched_oi_change"],5)
        self.assertIsNone(result["pe_matched_oi_change"])
        self.assertEqual(result["added_strikes"],1)

    def test_rolling_null_and_invalid_columns(self):
        self.assertEqual(DhanProvider.parse_rolling({"data":{"ce":None}},"ce"),[])
        data={"timestamp":[int(START.timestamp())],"strike":[100],"spot":[99],"close":[2],"oi":[None],"iv":[15]}
        parsed=DhanProvider.parse_rolling({"data":{"ce":data}},"ce")
        self.assertIsNone(parsed[0].oi)
        data["iv"]=[]
        with self.assertRaises(ProviderError):
            DhanProvider.parse_rolling({"data":{"ce":data}},"ce")

class StoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_persistence_minute_dedup_and_symbol_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"history.db"
            store=SnapshotStore(path)
            await store.open()
            now=utcnow()
            chain=OptionChainResponse(symbol="SENSEX",expiry="2026-09-24",spot=81000,rows=[OptionRow(strike=81000,ce_oi=10,pe_oi=20)],received_at=now)
            await store.record("dhan",chain)
            await store.record("dhan",chain)
            restarted=SnapshotStore(path)
            await restarted.open()
            day=now.astimezone(IST).date().isoformat()
            saved=await restarted.daily("dhan","SENSEX",day,day)
            self.assertEqual(len(saved),1)
            self.assertEqual(saved[0]["rows"][0]["ce_oi"],10)
            self.assertEqual(await restarted.daily("dhan","NIFTY",day,day),[])

if __name__=="__main__":
    unittest.main()
