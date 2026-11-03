from types import SimpleNamespace as NS
from datetime import datetime, timedelta
from copy import deepcopy
import unittest
from app.models.schemas import TrendFrame, ReferenceLevel, Candle, PriceZone
from app.services.market_data import IST
from app.services.market_view import assess_market
from app.services.notifications import ChangeDetector
from app.services.telegram_format import telegram_payload
from test_notifications import snapshot, NOW


def fixture():
    now = datetime(2026,9,24,12,15,tzinfo=IST)
    frames = [TrendFrame(minutes=m,bars=60,as_of=now,direction="UPTREND",ema20=100,ema50=98,
              rsi14=60,atr14=10,adx14=28,plus_di=30,minus_di=10,
              technical={"macd_histogram":2}) for m in (1,5,15,30,60)]
    bar = Candle(time=now-timedelta(minutes=5),open=101,close=102,high=103,low=100)
    research = NS(frames=frames[:3],broader_frames=frames[3:],chart_bars={"1":[bar],"5":[bar]},
        setups=[{"state":"CONFIRMED","direction":"UP","observed_at":now}],zones=[],
        levels=[ReferenceLevel(name="Low",price=80,kind="support",available_at=now-timedelta(hours=1)),
                ReferenceLevel(name="High",price=130,kind="resistance",available_at=now-timedelta(hours=1))],option_summary={})
    inputs = NS(chain=NS(expiry="2026-09-29",pcr=1.2,max_call_oi_strike=130,max_put_oi_strike=80,
                        received_at=now,source_at=None),daily_candles=[])
    return inputs,research,NS(usable_for_analysis=True),now


class AssessmentTests(unittest.TestCase):
    def test_quality_warns_without_changing_score_or_claiming_retest(self):
        i,r,q,n=fixture();before=assess_market(i,r,q,n)
        self.assertIn('No currently confirmed',before['signal_quality']['checks'][3]['text'])
        for adx in (None,19):
            r.frames[1].adx14=adx;v=assess_market(i,r,q,n)
            self.assertEqual(v['score'],before['score'])
            self.assertTrue(v['signal_quality']['label'].startswith('WAIT'))
            self.assertEqual(v['signal_quality']['tone'],'mixed')
        r.frames[1].adx14=28;r.setups[0].update(level_name='Previous high',retest={'status':'HELD'})
        v=assess_market(i,r,q,n)
        self.assertIn('Held after breakout',v['signal_quality']['checks'][3]['text'])
        r.setups[0]['observed_at']=n-timedelta(minutes=5)
        self.assertIn('No currently confirmed',assess_market(i,r,q,n)['signal_quality']['checks'][3]['text'])
    def test_hourly_context_works_with_existing_window_without_future_bars(self):
        from app.services.structure_engine import broader_analysis
        candles=[]
        start=datetime(2026,9,21,9,15,tzinfo=IST)
        for day in range(4):
            for minute in range(360):
                price=100+(day*360+minute)*.01
                candles.append(Candle(time=start+timedelta(days=day,minutes=minute),open=price,high=price+1,low=price-1,close=price+.1))
        now=start+timedelta(days=3,minutes=360)
        hourly=broader_analysis(candles,now)[1]
        self.assertEqual(hourly.bars,24)
        self.assertIsNone(hourly.ema50)
        self.assertEqual(hourly.direction,'UPTREND')
        self.assertIn('21 complete bars',hourly.technical['trend_basis'])
        hourly=broader_analysis(candles,now-timedelta(minutes=20))[1]
        self.assertLessEqual(hourly.as_of,now-timedelta(minutes=20))

    def test_full_support_budget_and_no_probability(self):
        v=assess_market(*fixture())
        self.assertEqual((v['bullish_score'],v['bearish_score'],v['coverage']),(100,0,100))
        self.assertEqual((v['phase'],v['confidence']),('SUPPORTED','STRONG'))
        self.assertEqual(v['positioning']['weight'],0)
        self.assertEqual([p['minutes'] for p in v['paths']],[5,10,15])
        self.assertNotIn('probability',set(v))

    def test_missing_higher_history_not_renormalized(self):
        i,r,q,n=fixture();r.broader_frames=[]
        v=assess_market(i,r,q,n)
        self.assertEqual((v['coverage'],v['bullish_score']),(70,70))
        self.assertNotEqual(v['phase'],'SUPPORTED')
        self.assertEqual(len(v['missing']),2)

    def test_future_stale_and_gap_frames_excluded(self):
        for mode in ('future','stale','gap'):
            i,r,q,n=fixture();f=r.broader_frames[1]
            if mode=='future':f.as_of=n+timedelta(seconds=1)
            elif mode=='stale':f.as_of=n-timedelta(hours=2)
            else:f.history_complete=False
            v=assess_market(i,r,q,n)
            self.assertEqual(v['coverage'],85)
            self.assertNotEqual(v['phase'],'SUPPORTED')
        i,r,q,n=fixture();r.frames[0].as_of=n+timedelta(seconds=1)
        self.assertEqual(assess_market(i,r,q,n)['status'],'UNAVAILABLE')
        q.usable_for_analysis=False
        self.assertIsNone(assess_market(i,r,q,n)['score'])

    def test_conflict_sideways_and_bearish_symmetry(self):
        i,r,q,n=fixture()
        for f in r.broader_frames:f.direction='DOWNTREND'
        v=assess_market(i,r,q,n)
        self.assertEqual(v['bearish_score'],30)
        self.assertEqual(v['confidence'],'LOW')
        for f in r.frames+r.broader_frames:
            f.direction='DOWNTREND';f.rsi14=40;f.plus_di=10;f.minus_di=30;f.technical={'macd_histogram':-2}
        r.setups[0]['direction']='DOWN'
        v=assess_market(i,r,q,n)
        self.assertEqual((v['score'],v['phase']),(-100,'SUPPORTED'))
        for f in r.frames+r.broader_frames:f.direction='MIXED'
        r.setups=[]
        self.assertEqual(assess_market(i,r,q,n)['phase'],'SIDEWAYS / MIXED')

    def test_extension_and_confirmed_zone_reduce_confidence(self):
        i,r,q,n=fixture();r.chart_bars['1'][0].close=120
        v=assess_market(i,r,q,n)
        self.assertEqual(v['phase'],'WAIT / RETEST')
        self.assertTrue(v['extended'])
        i,r,q,n=fixture()
        zone=PriceZone(kind='SUPPLY CANDIDATE',low=104,high=106,pivot_at=n-timedelta(minutes=20),confirmed_at=n)
        r.zones=[zone]
        self.assertTrue(assess_market(i,r,q,n)['blocked'])
        zone.confirmed_at=n+timedelta(minutes=5)
        self.assertFalse(assess_market(i,r,q,n)['blocked'])

    def test_no_levels_or_atr_no_numeric_path(self):
        i,r,q,n=fixture();r.levels=[]
        v=assess_market(i,r,q,n)
        self.assertEqual(v['coverage'],85)
        self.assertIn('no numeric path',v['paths'][0]['text'])
        i,r,q,n=fixture();r.frames[1].atr14=None
        self.assertIn('no numeric path',assess_market(i,r,q,n)['paths'][0]['text'])


class ViewAlertTests(unittest.TestCase):
    def test_telegram_weak_direction_is_amber_not_green(self):
        i,r,q,n=fixture();r.frames[1].adx14=18
        view=assess_market(i,r,q,n)
        message=telegram_payload({'symbol':'NIFTY','kind':'MARKET VIEW','market_view':view,'observed_at':NOW.isoformat()},'')['text']
        self.assertTrue(message.startswith('\U0001f7e1'))
        self.assertIn('WAIT - weak or unavailable trend strength',message)
        self.assertIn('No currently confirmed matching breakout',message)

    def snap(self, minute=0, phase='WAIT'):
        s=snapshot();v=assess_market(*fixture());v.update(as_of=(NOW+timedelta(minutes=minute)).isoformat(),phase=phase)
        s.research.market_view=v
        return s

    def test_early_change_before_next_five_min_close_and_duplicate(self):
        detector=ChangeDetector();detector.evaluate(self.snap(),NOW)
        next=self.snap(1,'EARLY WATCH')
        events=detector.evaluate(next,NOW+timedelta(minutes=1))
        self.assertEqual([e['kind'] for e in events],['MARKET VIEW'])
        self.assertEqual(events[0]['market_view']['phase'],'EARLY WATCH')
        self.assertEqual(detector.evaluate(next,NOW+timedelta(minutes=1)),[])

    def test_gap_recovery_stale_and_intrabar_do_not_alert(self):
        for mode in ('gap','stale','intrabar'):
            d=ChangeDetector();d.evaluate(self.snap(),NOW)
            minute=3 if mode=='gap' else 0 if mode=='intrabar' else 1
            s=self.snap(minute,'EARLY WATCH')
            if mode=='stale':s.quality.usable_for_analysis=False
            self.assertEqual(d.evaluate(s,NOW+timedelta(minutes=minute)),[])
        s.quality.usable_for_analysis=True
        self.assertEqual(d.evaluate(s,NOW+timedelta(minutes=minute)),[])

    def test_fifteen_minute_event_only_at_its_close(self):
        d=ChangeDetector();s=snapshot();d.evaluate(s,NOW)
        n=NOW+timedelta(minutes=5);s.research.frames[0].as_of=n
        s.research.indicator_signals={'15':{'status':'READY','as_of':n.isoformat(),
            'events':[{'key':'EMA','direction':'UP','title':'Cross','message':'A closed cross'}]}}
        events=d.evaluate(s,n)
        self.assertEqual(events[0]['key'],'15m:EMA')
        s.research.frames[0].as_of=n+timedelta(minutes=5)
        self.assertEqual(d.evaluate(s,n+timedelta(minutes=5)),[])

    def test_telegram_is_bounded_escaped_and_contains_context(self):
        v=assess_market(*fixture());v['supporting']=['<script>&'*1000];v['opposing']=['x'*2000]*10
        event={'symbol':'NIFTY','kind':'MARKET VIEW','market_view':v,'message':'<test>', 'observed_at':NOW.isoformat()}
        text=telegram_payload(event,'https://example.com')['text']
        self.assertNotIn('<script>',text)
        self.assertIn('Broader bias: BULLISH',text)
        self.assertIn('15m watch',text)
        self.assertIn('NOT chance of winning',text)
        self.assertLess(len(text),4096)

    def test_escaped_payload_budget_and_invalidated_setup_keeps_warning(self):
        v=assess_market(*fixture())
        for key in ('supporting','opposing','missing'):v[key]=['"&<>'*1000]*4
        for path in v['paths']:path['text']='"&<>'*1000
        v['invalidation']='"&<>'*1000
        event={'symbol':'NIFTY','kind':'MARKET VIEW','market_view':v,'message':'"&<>'*1000,'observed_at':NOW.isoformat()}
        self.assertLess(len(telegram_payload(event,'')['text']),4096)
        event.update(kind='SETUP INVALIDATED',setup={'direction':'UP','trigger':101,'invalidation':99})
        message=telegram_payload(event,'')['text']
        self.assertIn('does not confirm an opposite-direction setup',message)
        self.assertIn('99.00',message)
        self.assertLess(len(message),4096)

    def test_restored_outlook_and_corrupt_checkpoint(self):
        d=ChangeDetector();d.evaluate(self.snap(),NOW)
        # Checkpoints serialize this state; restore the outlook alongside legacy state.
        restored=ChangeDetector();restored.previous=deepcopy(d.previous);restored.resumed.add('NIFTY')
        events=restored.evaluate(self.snap(1,'EARLY WATCH'),NOW+timedelta(minutes=1))
        self.assertEqual([e['kind'] for e in events],['MARKET VIEW'])
        d.previous['NIFTY']['outlook']={'time':'invalid'}
        self.assertEqual(d.evaluate(self.snap(1,'EARLY WATCH'),NOW+timedelta(minutes=1)),[])
