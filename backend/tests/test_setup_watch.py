from datetime import datetime,timedelta
from types import SimpleNamespace as N
from unittest.mock import patch
import unittest
from app.services.market_data import IST
from app.services.setup_watch import setup_cards
from app.services.notifications import ChangeDetector

START=datetime(2026,9,18,9,15,tzinfo=IST)
def research(prices,gap=False):
    bars=[N(time=START+timedelta(minutes=5*i+(5 if gap and i>0 else 0)),open=p,high=p+1,low=p-1,close=p) for i,p in enumerate(prices)]
    return N(frames=[N(minutes=5,history_complete=True,as_of=bars[-1].time+timedelta(minutes=5),atr14=10,direction="UPTREND",adx14=20),
                     N(minutes=15,history_complete=True,direction="UPTREND")],
             chart_bars={"5":bars},levels=[N(name="Previous-day high",price=100,kind="resistance",available_at=START)],breakouts=[])
class SetupTests(unittest.TestCase):
    def test_retest_band_does_not_expand_with_later_volatility(self):
        r=research([102,103,106])
        # Later ATR jumps: a low of 105 must not touch the frozen 101.5 band.
        with patch('app.services.structure_engine.wilder_ranges',side_effect=[(10,20,1,1),(30,20,1,1),(100,20,1,1)]):
            card=setup_cards(r,True)[0]
        self.assertEqual(card['trigger'],101.5)
        self.assertEqual(card['retest']['status'],'AWAITING_RETEST')

    @patch('app.services.structure_engine.wilder_ranges',return_value=(10,20,1,1))
    def test_exact_trigger_close_is_not_a_held_retest(self,_):
        for prices,kind in [([102,103,101.5],'resistance'),([98,97,98.5],'support')]:
            r=research(prices);r.levels[0].kind=kind
            self.assertEqual(setup_cards(r,True)[0]['retest']['status'],'AWAITING_RETEST')

    @patch('app.services.structure_engine.wilder_ranges',return_value=(10,20,1,1))
    def test_held_timestamp_persists_but_new_breakout_requires_new_retest(self,_):
        first=setup_cards(research([102,103,102]),True)[0]['retest']
        later=setup_cards(research([102,103,102,104,102]),True)[0]['retest']
        self.assertEqual(first['as_of'],later['as_of'])
        restarted=setup_cards(research([102,103,102,99,102,103]),True)[0]['retest']
        self.assertEqual(restarted['status'],'AWAITING_RETEST')
        self.assertIsNone(restarted['as_of'])
        self.assertGreater(restarted['confirmed_at'],first['confirmed_at'])
    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_retest_requires_later_touch_and_close_and_invalidates(self,_):
        for prices,status in [([102,103],"AWAITING_RETEST"),([102,103,105],"AWAITING_RETEST"),
                              ([102,103,102],"HELD"),([102,103,100.5],"AWAITING_RETEST"),
                              ([102,103,102,99],"FAILED")]:
            r=research(prices);card=setup_cards(r,True)[0]
            self.assertEqual(card['retest']['status'],status)
            if status=='HELD':self.assertGreater(card['retest']['as_of'],card['retest']['confirmed_at'])
        r=research([98,97,98]);r.levels[0].kind='support'
        self.assertEqual(setup_cards(r,True)[0]['retest']['status'],'HELD')

    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_retest_gap_future_and_unknown_level_are_not_confirmation(self,_):
        r=research([102,103,102]);r.frames[0].as_of-=timedelta(minutes=5)
        self.assertEqual(setup_cards(r,True)[0]['retest']['status'],'AWAITING_RETEST')
        r=research([102,103,102]);r.chart_bars['5'][-1].time+=timedelta(minutes=5);r.frames[0].as_of+=timedelta(minutes=5)
        self.assertEqual(setup_cards(r,True)[0]['retest']['status'],'WAITING_BREAKOUT')
        r=research([102,103,102]);r.levels[0].available_at=r.frames[0].as_of
        self.assertEqual(setup_cards(r,True)[0]['retest']['status'],'WAITING_BREAKOUT')
    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_candidates_confirmation_and_invalidation(self,_):
        for prices,state in [([99],"WATCHING"),([102],"CANDIDATE"),([102,103],"CONFIRMED"),([102,103,100.5],"CONFIRMED"),([102,103,99],"INVALIDATED"),([102,99],"INVALIDATED")]:
            cards=setup_cards(research(prices),True)
            self.assertEqual(cards[0]["state"],state)
            self.assertEqual(cards[0]["invalidation"],100)
    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_gap_cannot_confirm_and_stale_is_hidden(self,_):
        self.assertEqual(setup_cards(research([102,103],True),True)[0]["state"],"CANDIDATE")
        self.assertEqual(setup_cards(research([102,103]),False),[])
    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_opening_range_does_not_use_formation_candles(self,_):
        r=research([102,103]);r.levels[0].available_at=START+timedelta(minutes=15)
        self.assertEqual(setup_cards(r,True)[0]["state"],"WATCHING")
    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_alert_on_transition_only(self,_):
        detector=ChangeDetector()
        def snapshot(prices):
            r=research(prices);r.setups=setup_cards(r,True)
            return N(provider="dhan",market=N(symbol="NIFTY"),quality=N(usable_for_analysis=True),research=r)
        first=snapshot([102])
        self.assertEqual(detector.evaluate(first,first.research.frames[0].as_of),[])
        second=snapshot([102,103]);now=second.research.frames[0].as_of
        self.assertEqual([e["kind"] for e in detector.evaluate(second,now)],["SETUP CONFIRMED"])
        self.assertEqual(detector.evaluate(second,now),[])
        third=snapshot([102,103,99])
        self.assertEqual([e["kind"] for e in detector.evaluate(third,third.research.frames[0].as_of)],["SETUP INVALIDATED"])

    @patch("app.services.structure_engine.wilder_ranges",return_value=(10,20,1,1))
    def test_downside_and_new_candidate_after_failure(self,_):
        r=research([98,97]);r.levels[0].kind="support"
        self.assertEqual(setup_cards(r,True)[0]["state"],"CONFIRMED")
        self.assertEqual(setup_cards(r,True)[0]["direction"],"DOWN")
        self.assertEqual(setup_cards(research([102,103,99,102]),True)[0]["state"],"CANDIDATE")
