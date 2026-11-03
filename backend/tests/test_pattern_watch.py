from datetime import datetime,timedelta
from copy import deepcopy
import unittest
from app.models.schemas import Candle
from app.services.market_data import IST
from app.services.pattern_watch import detect_patterns, pattern_history
from app.services.indicator_signals import observations
from app.services.telegram_format import telegram_payload


class PatternTests(unittest.TestCase):
    def test_five_minute_macd_survives_chart_only_alignment(self):
        from unittest.mock import patch
        import math
        start=datetime(2026,10,1,9,15,tzinfo=IST)
        bars=[Candle(time=start+timedelta(minutes=5*i),open=100+math.sin(i/3)*5,
                    high=106,low=94,close=100+math.sin(i/3)*5) for i in range(70)]
        found=False
        for length in range(51,70):
            now=bars[length-1].time+timedelta(minutes=5)
            fake=dict(key='MACD_ADX',category='PATTERN WATCH',observed_at=now.isoformat())
            with patch('app.services.pattern_watch.pattern_history',return_value=[fake]):
                events=observations(bars[:length],5,now)['events']
            if any(e['key']=='MACD' for e in events):
                found=True;break
        self.assertTrue(found,'Chart-only alignment must not suppress ordinary 5m MACD alerts')

    def point(self,i,close=100,rsi=50,**kw):
        b=Candle(time=datetime(2026,10,1,10,0,tzinfo=IST)+timedelta(minutes=i*5),open=close,high=close+1,low=close-1,close=close)
        return dict(bar=b,rsi=rsi,bb_lower=95,bb_upper=105,adx=28,macd=-1,macd_signal=0,plus_di=10,minus_di=20,**kw)

    def test_stretch_requires_both_and_strict_threshold(self):
        base=self.point(0)
        for close,rsi,count in [(94,23,1),(94,24,0),(95,23,0),(96,23,0),(94,31,0)]:
            events=detect_patterns([base,self.point(1,close,rsi)],5)
            stretch=[e for e in events if e['stage']=='STRETCH']
            self.assertEqual(len(stretch),count)
            if stretch:
                self.assertEqual(stretch[0]['direction'],'NEUTRAL')
                self.assertEqual(stretch[0]['observed_at'],'2026-10-01T10:10:00+05:30')

    def test_recovery_later_only_symmetric_and_no_repeat(self):
        for low in (True,False):
            points=[self.point(0),self.point(1,94 if low else 106,23 if low else 77),self.point(2,96 if low else 104,31 if low else 69),self.point(3,97 if low else 103,40 if low else 60)]
            events=detect_patterns(points,5)
            self.assertEqual([e['stage'] for e in events],['STRETCH','RECOVERY'])
            self.assertEqual(events[-1]['direction'],'UP' if low else 'DOWN')
            self.assertIn('93.00' if low else '107.00',events[-1]['invalidation'])

    def test_recovery_expires_and_resets_at_gap_or_new_session(self):
        for kind in ('expired','gap','session'):
            points=[self.point(0),self.point(1,94,23)]
            if kind=='expired':points += [self.point(i,94,25) for i in (2,3,4)]+[self.point(5,96,31)]
            elif kind=='gap':points+=[self.point(3,96,31)]
            else:
                p=self.point(2,96,31);p['bar']=p['bar'].model_copy(update={'time':p['bar'].time+timedelta(days=1)});points.append(p)
            self.assertNotIn('RECOVERY',[e['stage'] for e in detect_patterns(points,5)])

    def test_recovery_requires_price_and_rsi_and_inside_band(self):
        for close,rsi in [(95,31),(96,30),(106,40)]:
            events=detect_patterns([self.point(0),self.point(1,94,23),self.point(2,close,rsi)],5)
            self.assertNotIn('RECOVERY',[e['stage'] for e in events])

    def test_macd_requires_cross_di_and_strength(self):
        for adx,di,expected in [(25,30,True),(24,30,False),(25,5,False)]:
            p=self.point(1);p.update(macd=1,adx=adx,plus_di=di)
            events=detect_patterns([self.point(0),p],5)
            self.assertEqual(any(e['key']=='MACD_ADX' for e in events),expected)

    def test_closed_only_history_prefix_stable_and_paused_live(self):
        start=datetime(2026,10,1,9,15,tzinfo=IST)
        bars=[Candle(time=start+timedelta(minutes=5*i),open=100,high=101,low=99,close=100) for i in range(55)]
        bars[-2]=bars[-2].model_copy(update={'close':90,'low':89})
        bars[-1]=bars[-1].model_copy(update={'close':98,'low':97,'high':99,'open':98})
        now=bars[-1].time
        history=pattern_history(bars,5,now)
        self.assertTrue(any(e['stage']=='STRETCH' for e in history))
        self.assertEqual(history,pattern_history(bars[:-1],5,now))
        self.assertTrue(all(e['time']<int(now.timestamp()) for e in history))
        later=pattern_history(bars,5,now+timedelta(minutes=5))
        self.assertEqual(history,[e for e in later if e['time']<int(now.timestamp())])
        self.assertEqual(pattern_history(bars,5,now,False),[])
        self.assertEqual(observations(bars,5,now+timedelta(days=1))['events'],[])

    def test_telegram_distinct_bounded_escaped_not_relabelled(self):
        p=detect_patterns([self.point(0),self.point(1,94,23)],5)[0]
        p['title']='<unsafe>'*300
        message=telegram_payload({'kind':'PATTERN WATCH','symbol':'NIFTY','observed_at':p['observed_at'],'pattern':p,'market_view':{'status':'READY','direction':'DOWN','phase':'WAIT'}},'')['text']
        self.assertIn('PATTERN WATCH / NIFTY / 5m',message.splitlines()[0])
        self.assertIn('Watch next',message);self.assertIn('Invalidation / limit',message)
        self.assertNotIn('<unsafe>',message);self.assertLess(len(message),4096)

    def test_monitor_baseline_adjacent_only_and_pattern_payload(self):
        from types import SimpleNamespace as NS
        from app.services.notifications import ChangeDetector
        n=datetime(2026,10,1,11,0,tzinfo=IST)
        frame=NS(minutes=5,as_of=n,history_complete=True,direction='MIXED',adx14=15,atr14=10)
        p=detect_patterns([self.point(0),self.point(1,94,23)],5)[0]
        signal={'status':'READY','as_of':n.isoformat(),'events':[p]}
        snap=NS(provider='dhan',market=NS(symbol='NIFTY'),quality=NS(usable_for_analysis=True),research=NS(frames=[frame],breakouts=[],setups=[],chart_bars={},indicator_signals={'5':signal}))
        d=ChangeDetector();self.assertEqual(d.evaluate(snap,n),[])
        n+=timedelta(minutes=5);frame.as_of=n;signal['as_of']=n.isoformat();p['observed_at']=n.isoformat()
        events=d.evaluate(snap,n)
        self.assertEqual(events,[])  # 5m patterns are chart context only
        self.assertEqual(d.evaluate(snap,n),[])
        n+=timedelta(minutes=10);frame.as_of=n;signal['as_of']=n.isoformat()
        self.assertEqual(d.evaluate(snap,n),[])
        snap.quality.usable_for_analysis=False
        self.assertEqual(d.evaluate(snap,n),[])
