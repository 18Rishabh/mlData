import unittest
from datetime import datetime,timedelta
from types import SimpleNamespace as NS
from copy import deepcopy
from app.models.schemas import Candle
from app.services.market_data import IST
from app.services.indicator_signals import observations
from app.services.option_chart import option_research
from app.services.notifications import ChangeDetector

class IndicatorTests(unittest.TestCase):
    def bars(self):
        start=datetime(2026,9,23,9,15,tzinfo=IST)
        return [Candle(time=start+timedelta(minutes=i),open=100,high=101,low=99,close=100) for i in range(60)]

    def test_cross_is_event_not_continuous_state(self):
        bars=self.bars();bars[-1]=bars[-1].model_copy(update={'close':105,'high':106})
        now=bars[-1].time+timedelta(minutes=1)
        result=observations(bars,1,now)
        event=next(e for e in result['events'] if e['key']=='EMA20_30')
        self.assertEqual(event['direction'],'UP')
        self.assertEqual(event['observed_at'],now.isoformat())
        bars.append(Candle(time=now,open=105,high=106,low=104,close=105))
        self.assertNotIn('EMA20_30',[e['key'] for e in observations(bars,1,now+timedelta(minutes=1))['events']])

    def test_bearish_stale_gapped_and_incomplete(self):
        bars=self.bars();bars[-1]=bars[-1].model_copy(update={'close':95,'low':94})
        now=bars[-1].time+timedelta(minutes=1)
        self.assertEqual(next(e for e in observations(bars,1,now)['events'] if e['key']=='EMA20_30')['direction'],'DOWN')
        self.assertEqual(observations(bars,1,now+timedelta(hours=1))['events'],[])
        del bars[30]
        self.assertEqual(observations(bars,1,now)['status'],'PAUSED')
        self.assertEqual(observations(bars[:20],1,now)['status'],'WARMING UP')

    def test_option_chart_never_borrows_index_levels_or_unclosed_bar(self):
        bars=self.bars();now=bars[-1].time
        view=option_research(bars,now)
        self.assertEqual(view.levels,[])
        self.assertLess(view.chart_bars['1'][-1].time,now)
        self.assertIn('30',view.chart_emas['1'])
        self.assertIn('rsi',view.chart_technicals['1'])

    def test_indicator_monitor_baseline_dedup_gap_stale(self):
        now=datetime(2026,9,23,10,15,tzinfo=IST)
        frame=NS(minutes=5,as_of=now,history_complete=True,direction='MIXED',adx14=15,atr14=10)
        signal={'status':'READY','as_of':now.isoformat(),'summary':'Mixed','events':[{'key':'EMA20_30','direction':'UP','title':'Bullish cross','message':'EMA crossed'}]}
        snap=NS(provider='dhan',market=NS(symbol='NIFTY'),quality=NS(usable_for_analysis=True),research=NS(frames=[frame],breakouts=[],setups=[],chart_bars={},indicator_signals={'5':signal}))
        detector=ChangeDetector();self.assertEqual(detector.evaluate(snap,now),[])
        now+=timedelta(minutes=5);frame.as_of=now;signal['as_of']=now.isoformat()
        events=detector.evaluate(snap,now)
        self.assertEqual(events[0]['kind'],'INDICATOR UP')
        self.assertIn('15m context: unavailable',events[0]['message'])
        self.assertEqual(detector.evaluate(snap,now),[])
        now+=timedelta(minutes=10);frame.as_of=now;signal['as_of']=now.isoformat()
        self.assertEqual(detector.evaluate(snap,now),[])
        snap.quality.usable_for_analysis=False
        self.assertEqual(detector.evaluate(snap,now),[])

    def test_vwap_requires_session_open_and_complete_volume(self):
        bars=[b.model_copy(update={'volume':10}) for b in self.bars()]
        now=bars[-1].time+timedelta(minutes=1)
        view=option_research(bars,now)
        self.assertAlmostEqual(view.chart_technicals['1']['vwap'][-1]['value'],100)
        self.assertEqual(option_research(bars[1:],now).chart_technicals['1']['vwap'],[])
        bars[20]=bars[20].model_copy(update={'volume':None})
        points=option_research(bars,now).chart_technicals['1']['vwap']
        self.assertEqual(len(points),20)

    def test_fvg_only_after_third_bar_and_no_session_bridge(self):
        bars=self.bars();bars[-1]=bars[-1].model_copy(update={'open':104,'high':106,'low':103,'close':105})
        now=bars[-1].time+timedelta(minutes=1)
        self.assertIn('FVG',[e['key'] for e in observations(bars,1,now)['events']])
        bars[-1]=bars[-1].model_copy(update={'time':bars[-1].time+timedelta(days=1)})
        self.assertNotIn('FVG',[e['key'] for e in observations(bars,1,bars[-1].time+timedelta(minutes=1))['events']])

class OptionEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_contract_validation_and_no_substitution(self):
        from unittest.mock import AsyncMock,patch
        from fastapi import HTTPException
        from app.api.routes import option_chart
        row=NS(strike=25000,ce_lot_size=75,ce_security_id='123')
        provider=NS(supported_symbols=lambda:['NIFTY'],explorer_expiries=AsyncMock(return_value=['2026-09-29']),option_chain=AsyncMock(return_value=NS()),option_candles=AsyncMock(return_value=[]))
        metadata=NS(enrich=AsyncMock(return_value={'options':NS(rows=[row])}))
        request=NS(app=NS(state=NS(dashboard=NS(provider=provider),contract_metadata=metadata)))
        result=await option_chart('NIFTY',request,'2026-09-29',25000,'ce')
        self.assertEqual(result['security_id'],'123');self.assertFalse(result['usable'])
        provider.option_candles.assert_awaited_once_with('NIFTY','123')
        for expiry,strike,side in [('2026-09-30',25000,'ce'),('2026-09-29',24900,'ce'),('2026-09-29',25000,'bad')]:
            with self.assertRaises(HTTPException):await option_chart('NIFTY',request,expiry,strike,side)
        self.assertEqual(provider.option_candles.await_count,1)

class IndicatorTelegramTests(unittest.TestCase):
    def test_indicator_message_is_explanatory_and_escaped(self):
        from app.services.telegram_format import telegram_payload
        result=telegram_payload({'kind':'INDICATOR UP','symbol':'NIFTY','observed_at':'2026-09-23T10:00:00+05:30','message':'EMA20 < EMA30 was previous; now crossed above. 15m context: MIXED.'},'https://example.com')
        self.assertIn('BULLISH INDICATOR EVENT',result['text'])
        self.assertIn('&lt;',result['text'])
        self.assertIn('15m context: MIXED',result['text'])
        self.assertLess(len(result['text']),4096)

class PatternTests(unittest.TestCase):
    def test_confirmed_pivot_break_not_repeated(self):
        bars=IndicatorTests().bars()
        bars[50]=bars[50].model_copy(update={'high':110})
        bars[57]=bars[57].model_copy(update={'open':101})
        bars[-1]=bars[-1].model_copy(update={'close':111,'high':112})
        now=bars[-1].time+timedelta(minutes=1)
        keys={e['key'] for e in observations(bars,1,now)['events']}
        self.assertIn('BOS_UP',keys);self.assertIn('OB_UP',keys)
        bars.append(Candle(time=now,open=111,high=115,low=110,close=114))
        keys={e['key'] for e in observations(bars,1,now+timedelta(minutes=1))['events']}
        self.assertNotIn('BOS_UP',keys)

class StructureLabelTests(unittest.TestCase):
    def swing_bars(self,h1,h2,l1,l2,close):
        bars=IndicatorTests().bars()
        bars[35]=bars[35].model_copy(update={'high':h1})
        bars[50]=bars[50].model_copy(update={'high':h2})
        bars[40]=bars[40].model_copy(update={'low':l1})
        bars[53]=bars[53].model_copy(update={'low':l2})
        bars[-1]=bars[-1].model_copy(update={'close':close,'high':close+1})
        return bars,bars[-1].time+timedelta(minutes=1)

    def bos(self,bars,now):
        return next(e for e in observations(bars,1,now)['events'] if e['key']=='BOS_UP')

    def test_break_against_downtrend_is_change_of_character(self):
        event=self.bos(*self.swing_bars(108,105,92,90,106))
        self.assertEqual(event['structure'],'CHOCH')
        self.assertIn('Change of character',event['title'])
        self.assertIn('not a buy or sell signal',event['message'])

    def test_break_with_uptrend_is_continuation(self):
        event=self.bos(*self.swing_bars(105,108,90,92,109))
        self.assertEqual(event['structure'],'CONTINUATION')

    def test_mixed_swings_are_unclear(self):
        event=self.bos(*self.swing_bars(105,108,92,90,109))
        self.assertEqual(event['structure'],'UNCLEAR')

    def test_prior_structure_needs_two_pivots_each(self):
        from app.services.indicator_signals import prior_structure
        self.assertEqual(prior_structure([(1,10)],[(2,5),(3,6)]),'UNKNOWN')
        self.assertEqual(prior_structure([(1,10),(4,12)],[(2,5),(5,6)]),'UP')
        self.assertEqual(prior_structure([(1,12),(4,10)],[(2,6),(5,5)]),'DOWN')
        self.assertEqual(prior_structure([(1,10),(4,12)],[(2,6),(5,5)]),'MIXED')

class SeriesConsistencyTests(unittest.TestCase):
    def test_streaming_panes_match_scalar_formulas(self):
        import math
        from app.services.technical_context import oscillator_series,momentum_bands
        from app.services.structure_engine import wilder_ranges
        from app.services.indicators import rsi
        bars=IndicatorTests().bars()
        bars=[b.model_copy(update={'open':100+math.sin(i)*2,'close':100+math.cos(i)*2,'high':104+i*.02,'low':96-i*.01}) for i,b in enumerate(bars)]
        for length in (15,28,34,60):
            sample=bars[:length];series=oscillator_series(sample);closes=[b.close for b in sample]
            _,adx,pdi,mdi=wilder_ranges(sample)
            expected=dict(rsi=rsi(closes),adx=adx,plus_di=pdi,minus_di=mdi,**momentum_bands(closes))
            for key in ('rsi','adx','plus_di','minus_di','macd','macd_signal'):
                if expected.get(key) is not None:self.assertAlmostEqual(series[key][-1]['value'],expected[key],places=4)
