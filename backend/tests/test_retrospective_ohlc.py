import unittest
from datetime import datetime,timedelta
from app.services.market_data import IST
from scripts.retrospective_ohlc import run

class HistoricalOHLCTests(unittest.TestCase):
    def test_baseline_uses_only_candles_closed_before_creation(self):
        start=datetime(2026,10,1,9,50,tzinfo=IST)
        bars=[dict(time=(start+timedelta(minutes=i)).isoformat(),open=100+i,high=102+i,low=99+i,close=101+i) for i in range(80)]
        # At10:00:12 the 10:00 bar is unfinished; it must not determine the baseline.
        bars[10].update(open=110,high=110,low=1,close=1)
        event=dict(id='e',symbol='NIFTY',kind='INDICATOR UP',key='RSI50',created_at=start.replace(hour=10,minute=0,second=12).isoformat(),observed_at=start.replace(hour=10,minute=0).isoformat(),market_view={})
        summary,rows=run([event],{'NIFTY':bars},start+timedelta(hours=2))
        self.assertEqual(rows[0]['baseline_direction'],'UP')
        self.assertEqual(rows[0]['reference_at'],'2026-10-01T10:01:00+05:30')
        self.assertGreater(rows[0]['return_15'],0)
        self.assertNotIn('delivery_evidence',event) # proxy never changes original records
    def test_duplicate_history_rejected(self):
        bar=dict(time='2026-10-01T10:00:00+05:30',open=100,high=102,low=99,close=101)
        with self.assertRaises(ValueError):run([],{'NIFTY':[bar,bar]},datetime(2026,10,2,tzinfo=IST))
