from datetime import datetime,timedelta
import unittest
from app.models.schemas import Candle
from app.services.market_data import IST
from app.services.candle_patterns import candle_history,developing_candle
from app.services.notifications import pattern_alert_allowed,ChangeDetector
from app.services.telegram_format import telegram_payload

class CandleTests(unittest.TestCase):
    start=datetime(2026,10,1,9,15,tzinfo=IST)
    def bar(self,i,o,h,l,c,minutes=15):
        return Candle(time=self.start+timedelta(minutes=i*minutes),open=o,high=h,low=l,close=c)
    def hammer(self):
        return [self.bar(0,106,107,103,104),self.bar(1,104,105,101,102),self.bar(2,102,103,99,100),self.bar(3,99,101.2,95,101)]
    def events(self,bars,now=None):
        return candle_history(bars,15,now or bars[-1].time+timedelta(minutes=15))
    def test_hammer_closed_then_later_break_and_no_repaint(self):
        bars=self.hammer();formed=self.events(bars)
        self.assertEqual([e['key'] for e in formed],['HAMMER'])
        self.assertEqual(self.events(bars,bars[-1].time),[])
        bars.append(self.bar(4,101,104,100,103))
        full=self.events(bars)
        self.assertEqual(full[:1],formed)
        self.assertEqual(full[-1]['stage'],'FOLLOW_THROUGH')
        self.assertEqual(full[-1]['pattern_high'],101.2)
    def test_wrong_trend_is_not_hammer_and_star_symmetry(self):
        bars=self.hammer()
        reflected=[b.model_copy(update=dict(open=210-b.open,high=210-b.low,low=210-b.high,close=210-b.close)) for b in bars]
        self.assertEqual(self.events(reflected)[0]['key'],'SHOOTING_STAR')
        bars[:3]=reflected[:3]
        self.assertNotIn('HAMMER',[e['key'] for e in self.events(bars)])
    def test_engulfing_body_and_prior_trend(self):
        bars=self.hammer()[:3]+[self.bar(3,99,104,98,103)]
        self.assertIn('ENGULF_UP',[e['key'] for e in self.events(bars)])
        bars[-1]=self.bar(3,100,103,99,102) # exact equal body is excluded
        self.assertNotIn('ENGULF_UP',[e['key'] for e in self.events(bars)])
    def test_gap_invalidation_expiry_and_incomplete(self):
        for extra in ([self.bar(5,101,104,100,103)],
                      [self.bar(4,98,99,93,94),self.bar(5,101,104,100,103)],
                      [self.bar(4,99,101,98,100),self.bar(5,99,101,98,100),self.bar(6,101,104,100,103)]):
            self.assertNotIn('FOLLOW_THROUGH',[e['stage'] for e in self.events(self.hammer()+extra)])
        self.assertEqual(candle_history(self.hammer(),15,self.start+timedelta(hours=2),False),[])
    def test_notification_policy_and_doji(self):
        doji=self.events([self.bar(0,100,102,98,100.1)])[0]
        self.assertEqual(doji['direction'],'NEUTRAL')
        for category,stage,allowed in [('CANDLE WATCH','CONTEXT',False),('CANDLE WATCH','FORMED',False),('CANDLE WATCH','FOLLOW_THROUGH',True),('PATTERN WATCH','STRETCH',True)]:
            e=dict(category=category,stage=stage)
            self.assertFalse(pattern_alert_allowed(e,5))
            self.assertEqual(pattern_alert_allowed(e,15),allowed)
    def test_developing_contiguous_closed_only_fresh_and_session(self):
        bars=[self.bar(i,100,102,99,101,1) for i in range(4)]
        now=self.start+timedelta(minutes=3,seconds=20)
        p=developing_candle(bars,5,now)
        self.assertEqual(p['completed_minutes'],3)
        self.assertEqual(p['bar']['close'],101)
        self.assertIsNone(developing_candle(bars[1:],5,now))
        self.assertIsNone(developing_candle(bars[:1],5,now))
        self.assertIsNone(developing_candle(bars,5,self.start-timedelta(minutes=1)))
        self.assertIsNone(developing_candle(bars,1,now))
    def test_candle_telegram_explains_original_and_later_close(self):
        p=self.events(self.hammer()+[self.bar(4,101,104,100,103)])[-1]
        text=telegram_payload(dict(kind='CANDLE WATCH',symbol='NIFTY',observed_at=p['observed_at'],pattern=p),'')['text']
        self.assertIn('CANDLE WATCH / NIFTY / 15m',text)
        self.assertIn('Original pattern closed',text)
        self.assertIn('Invalidation / limit',text)
        self.assertLess(len(text),4096)

    def test_monitor_fifteen_follow_through_only(self):
        from types import SimpleNamespace as NS
        now=self.start+timedelta(minutes=70)
        frame=NS(minutes=5,as_of=now,history_complete=True,direction='MIXED',adx14=15,atr14=10)
        p=self.events(self.hammer()+[self.bar(4,101,104,100,103)])[-1]
        signal=dict(status='READY',as_of=now.isoformat(),events=[p])
        snap=NS(provider='dhan',market=NS(symbol='NIFTY'),quality=NS(usable_for_analysis=True),research=NS(frames=[frame],breakouts=[],setups=[],chart_bars={},indicator_signals={'15':signal}))
        detector=ChangeDetector();self.assertEqual(detector.evaluate(snap,now),[])
        now+=timedelta(minutes=5);frame.as_of=now;signal['as_of']=now.isoformat()
        events=detector.evaluate(snap,now)
        self.assertEqual(len(events),1);self.assertEqual(events[0]['kind'],'CANDLE WATCH')
        self.assertEqual(events[0]['pattern']['minutes'],15)
        self.assertEqual(detector.evaluate(snap,now),[])
