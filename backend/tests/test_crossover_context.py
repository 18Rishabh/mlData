import unittest
from datetime import datetime,timedelta
from app.models.schemas import Candle
from app.services.market_data import IST
from app.services.structure_engine import frame_analysis
from app.services.indicator_signals import observations
from app.services.crossover_context import assess_cross

class CrossoverContextTests(unittest.TestCase):
    def bars(self,size=205):
        start=datetime(2026,9,23,9,15,tzinfo=IST)
        result=[]
        for i in range(size):
            close=100 if i<200 else 110+(i-200)*10
            opening=100 if i<=200 else close-10
            result.append(Candle(time=start+timedelta(minutes=i),open=opening,high=max(101,close),low=min(99,opening-1) if i<200 else opening-1,close=close,volume=None))
        return result
    def review(self,bars):
        now=bars[-1].time+timedelta(minutes=1)
        return assess_cross(bars,1,frame_analysis(bars,1,now))
    def test_new_cross_waits_and_first_supporting_follow_through_only(self):
        bars=self.bars()
        first=self.review(bars[:201])
        self.assertFalse(first['follow_through'])
        self.assertTrue(any('later completed candle' in c for c in first['concerns']))
        supported=self.review(bars[:204])
        self.assertEqual(supported['verdict'],'SUPPORTING EVIDENCE')
        self.assertTrue(supported['follow_through'])
        self.assertEqual(supported['cross_age_bars'],3)
        for length,expected in [(201,False),(204,True),(205,False)]:
            subset=bars[:length];events=observations(subset,1,subset[-1].time+timedelta(minutes=1))['events']
            self.assertEqual(any(e['key']=='EMA20_30_FOLLOW_THROUGH' for e in events),expected)
            self.assertEqual(any(e['key']=='EMA20_SMA50_FOLLOW_THROUGH' for e in events),expected)
    def test_missing_200_and_volume_remain_unavailable(self):
        result=self.review(self.bars(60))
        self.assertTrue(any('EMA200' in m for m in result['missing']))
        self.assertIn('unavailable',result['volume_context'])
        self.assertIsNone(result['swing_reference'])
    def test_mirrored_bearish_rules_and_zero_range(self):
        bullish=self.bars(204)
        bearish=[Candle(time=b.time,open=300-b.open,high=300-b.low,low=300-b.high,close=300-b.close) for b in bullish]
        result=self.review(bearish)
        self.assertEqual(result['direction'],'DOWN')
        self.assertEqual(result['verdict'],'SUPPORTING EVIDENCE')
        flat=[Candle(time=b.time,open=100,high=100,low=100,close=100) for b in bullish]
        self.assertNotEqual(self.review(flat)['verdict'],'SUPPORTING EVIDENCE')
    def test_repeated_crosses_and_gap_never_count_as_follow_through(self):
        bars=self.bars(200)
        for i,value in enumerate([110,90,110,90,110]):
            bars.append(Candle(time=bars[-1].time+timedelta(minutes=1),open=100,high=max(101,value),low=min(99,value),close=value))
        result=self.review(bars)
        self.assertGreaterEqual(result['recent_crosses'],2)
        self.assertEqual(result['verdict'],'HIGH WHIPSAW RISK')
        bars=self.bars(204);bars[-1]=bars[-1].model_copy(update={'time':bars[-1].time+timedelta(minutes=1)})
        self.assertEqual(self.review(bars)['verdict'],'INSUFFICIENT EVIDENCE')
    def test_no_future_candle_interpretation(self):
        bars=self.bars(204)
        self.assertEqual(observations(bars,1,bars[-1].time)['status'],'PAUSED')

    def test_countertrend_filter_is_explicit_and_not_a_pass(self):
        bars=self.bars(204)
        for i in range(150):bars[i]=bars[i].model_copy(update={'open':200,'high':201,'low':199,'close':200})
        result=self.review(bars)
        self.assertEqual(result['direction'],'UP')
        self.assertTrue(any('EMA200' in c and 'conflicts' in c for c in result['concerns']))
        self.assertNotEqual(result['verdict'],'SUPPORTING EVIDENCE')
    def test_alert_title_carries_risk_grade_and_retains_reference(self):
        from app.services.telegram_format import telegram_payload
        bars=self.bars(201);now=bars[-1].time+timedelta(minutes=1)
        event=next(e for e in observations(bars,1,now)['events'] if e['key']=='EMA20_30')
        payload=telegram_payload(dict(event,kind='INDICATOR UP',symbol='NIFTY'),'https://example.com')
        self.assertIn('HIGH WHIPSAW RISK',payload['text'].splitlines()[0])
        self.assertIn('EMA200',payload['text'])
        self.assertIn('option-premium stops',payload['text'])
        self.assertLess(len(payload['text']),4096)
