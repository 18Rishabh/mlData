import unittest
from datetime import datetime
from types import SimpleNamespace
from app.services.market_data import IST
from app.services.technical_context import daily_pivots

class PivotTests(unittest.TestCase):
    def test_formula_and_partial_exclusion(self):
        old=SimpleNamespace(time=datetime(2026,9,18,tzinfo=IST),high=110,low=90,close=100)
        today=SimpleNamespace(time=datetime(2026,9,21,tzinfo=IST),high=999,low=1,close=500)
        result=daily_pivots([today,old],datetime(2026,9,21,12,tzinfo=IST))
        self.assertEqual(result['source_date'],'2026-09-18')
        self.assertEqual([v['price'] for v in result['levels']],[140,120,110,100,90,80,60])
    def test_missing_and_invalid(self):
        now=datetime(2026,9,21,tzinfo=IST)
        self.assertIsNone(daily_pivots([],now))
        for close in [float('nan'),111,0]:
            bar=SimpleNamespace(time=datetime(2026,9,18,tzinfo=IST),high=110,low=90,close=close)
            self.assertIsNone(daily_pivots([bar],now))


class MomentumBandTests(unittest.TestCase):
    def test_constant_and_warmup(self):
        from app.services.technical_context import momentum_bands
        self.assertEqual(momentum_bands([100]*19), {})
        self.assertNotIn('macd', momentum_bands([100]*25))
        self.assertNotIn('macd_signal', momentum_bands([100]*33))
        result=momentum_bands([100]*34)
        self.assertEqual(result, dict(bb_middle=100,bb_upper=100,bb_lower=100,macd=0,macd_signal=0,macd_histogram=0))
        self.assertEqual(momentum_bands([100]*33+[float('nan')]), {})

    def test_linear_fixture(self):
        from app.services.technical_context import momentum_bands
        result=momentum_bands(list(range(1,35)))
        self.assertEqual(result['macd'],7)
        self.assertEqual(result['macd_signal'],7)
        self.assertEqual(result['macd_histogram'],0)
        self.assertEqual(result['bb_middle'],24.5)
        self.assertAlmostEqual(result['bb_upper'],36.0326,places=4)
        self.assertAlmostEqual(result['bb_lower'],12.9674,places=4)

    def test_gap_withheld(self):
        from app.models.schemas import Candle
        from app.services.structure_engine import frame_analysis
        from datetime import timedelta
        start=datetime(2026,9,21,9,15,tzinfo=IST)
        bars=[Candle(time=start+timedelta(minutes=i),open=100,high=100,low=100,close=100) for i in range(40) if i!=20]
        frame=frame_analysis(bars,1,start+timedelta(minutes=40))
        self.assertFalse(frame.history_complete)
        self.assertEqual(frame.technical,{})


class SupertrendTests(unittest.TestCase):
    def test_seed_warmup_and_switches(self):
        from app.services.technical_context import supertrend
        bars=[SimpleNamespace(high=101,low=99,close=100) for _ in range(10)]
        self.assertEqual(supertrend(bars[:9]),{})
        self.assertEqual(supertrend(bars),{'supertrend':106.0,'supertrend_direction':'DOWN'})
        # ATR becomes 2.6 on the jump; lower band 107 - 3*2.6 = 99.2.
        bars.append(SimpleNamespace(high=108,low=106,close=107))
        self.assertEqual(supertrend(bars),{'supertrend':99.2,'supertrend_direction':'UP'})
        bars.append(SimpleNamespace(high=91,low=89,close=90))
        self.assertEqual(supertrend(bars)['supertrend_direction'],'DOWN')

    def test_flat_and_invalid(self):
        from app.services.technical_context import supertrend
        bars=[SimpleNamespace(high=100,low=100,close=100) for _ in range(20)]
        self.assertEqual(supertrend(bars)['supertrend'],100)
        bars[-1].close=float('nan')
        self.assertEqual(supertrend(bars),{})


class ChartTechnicalTests(unittest.TestCase):
    def test_series_matches_readings_and_prefix(self):
        from app.services.technical_context import chart_technicals, momentum_bands, supertrend
        from datetime import timedelta
        start=datetime(2026,9,21,9,15,tzinfo=IST)
        bars=[SimpleNamespace(time=start+timedelta(minutes=i),high=102+i%7,low=98+i%7,close=100+i%7) for i in range(300)]
        result=chart_technicals(bars,True)
        self.assertEqual(len(result['supertrend']),240)
        self.assertEqual(result['supertrend'][-1]['value'],supertrend(bars)['supertrend'])
        self.assertEqual(result['bb_upper'][-1]['value'],momentum_bands([b.close for b in bars])['bb_upper'])
        prefix=chart_technicals(bars[:100],True)
        self.assertEqual(prefix['supertrend'][-1],result['supertrend'][39])
        self.assertEqual(chart_technicals(bars,False),{})
        self.assertEqual(result['bb_upper'][0]['time'],int(bars[60].time.timestamp()))
