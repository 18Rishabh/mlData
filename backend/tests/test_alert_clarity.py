import unittest
from test_market_view import fixture
from app.services.market_view import assess_market
from app.services.telegram_format import telegram_payload
from test_option_watch import sample
from app.services.option_watch import option_watch
from app.services.option_observations import observe
from datetime import timedelta


class AlertClarityTests(unittest.TestCase):
    def test_short_term_conflict_keeps_score_but_withholds_support(self):
        i,r,q,n=fixture()
        original=assess_market(i,r,q,n)
        r.frames[0].direction='DOWNTREND'
        view=assess_market(i,r,q,n)
        self.assertEqual(view['score'],original['score'])
        self.assertEqual(view['phase'],'WAIT')
        self.assertTrue(view['short_term']['conflicts_with_broader'])
        self.assertEqual(view['signal_quality']['label'],'WAIT - short-term direction conflicts')
        self.assertTrue(any('1m trend opposes' in s for s in view['opposing']))

    def test_opposite_event_is_never_headlined_as_broader_direction(self):
        for direction,kind in [('DOWN','INDICATOR UP'),('UP','INDICATOR DOWN')]:
            view=assess_market(*fixture());view['direction']=direction
            output=telegram_payload({'symbol':'NIFTY','kind':kind,'market_view':view,'observed_at':view['as_of']},'')['text']
            self.assertIn('WAIT / CONFLICTING DIRECTIONS',output.splitlines()[0])
            self.assertIn('Event direction opposes',output)
            self.assertIn('Observed event:',output)

    def test_wait_and_invalidation_lead_over_broader_bias(self):
        view=assess_market(*fixture());view['phase']='WAIT / RETEST'
        event={'symbol':'SENSEX','kind':'MARKET VIEW','market_view':view,'observed_at':view['as_of']}
        output=telegram_payload(event,'')['text']
        self.assertIn('OBSERVATION / WAIT / RETEST',output.splitlines()[0])
        self.assertNotIn('BULLISH',output.splitlines()[0])
        event.update(kind='SETUP INVALIDATED',setup={'direction':'DOWN','trigger':100,'invalidation':101})
        self.assertIn('SETUP INVALIDATED',telegram_payload(event,'')['text'].splitlines()[0])

    def test_conflict_with_observations_stays_within_telegram_budget(self):
        c,v,u,n=sample()
        v['option_watch']=option_watch(c,v,u,n)
        old=c.model_dump(mode='json');old['received_at']=(n-timedelta(minutes=5)).isoformat()
        v['option_watch']['observations']=observe(c,old,n,True)
        v['short_term']={'conflicts_with_broader':True}
        for key in ('supporting','opposing','missing'): v[key]=['<>&"'*1000]*4
        for path in v['paths']:path['text']='<>&"'*1000
        v['invalidation']='<>&"'*1000
        message=telegram_payload({'symbol':'BANKNIFTY','kind':'INDICATOR DOWN','market_view':v,'observed_at':n.isoformat(),'message':'<>&"'*1000},'')['text']
        self.assertLess(len(message),4096)
