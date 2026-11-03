import unittest
from datetime import timedelta
from app.services.greek_review import review
from app.services.buying_watch import assess
from app.services.telegram_format import telegram_payload
from test_buying_watch import fixture


class GreekTests(unittest.TestCase):
    def test_overflow_is_unknown_not_infinite_json(self):
        import json
        r,c,n=fixture();option=r.market_view['option_watch']
        option['contracts'][0]['vega']=1e308
        option['observations']['contracts'][0]['iv_change']=2
        result=review(option,n)
        self.assertFalse(result['contracts'][0]['buying_ok'])
        json.dumps(result,allow_nan=False)

    def test_values_signs_and_sensitivity(self):
        r,c,n=fixture();data=review(r.market_view['option_watch'],n)
        ce,pe=data['contracts']
        self.assertTrue(ce['buying_ok']);self.assertTrue(pe['buying_ok'])
        self.assertEqual(ce['effects']['underlying_up_one'],.5)
        self.assertEqual(pe['effects']['underlying_up_one'],-.5)
        self.assertEqual(ce['effects']['iv_up_one_pp'],2)
        self.assertEqual(ce['effects']['iv_down_one_pp'],-2)
        self.assertAlmostEqual(ce['iv_only_sensitivity'],.1)
        self.assertNotIn('theta_per_day',ce['effects'])

    def test_iv_fall_and_rise_block_buying_with_values_visible(self):
        for change,state in [(-2,'RAPID IV FALL'),(2,'RAPID IV RISE'),(-.5,'IV FALLING')]:
            r,c,n=fixture();r.market_view['option_watch']['observations']['contracts'][0]['iv_change']=change
            result=assess(r,c,True,n)
            self.assertEqual(result['signal'],'WAIT')
            greek=result['greek_review']['contracts'][0]
            self.assertEqual(greek['iv_state'],state)
            self.assertEqual(greek['iv_only_sensitivity'],change*2)
            self.assertFalse(greek['buying_ok'])
            self.assertTrue(result['reasons'][0].startswith('Greeks / IV:'))

    def test_missing_identity_expiry_window_source_and_sign(self):
        for mode in ('identity','expiry','window','stale','future','missing','zero_iv','delta','gamma','theta','vega','end','source'):
            r,c,n=fixture();option=r.market_view['option_watch'];obs=option['observations']
            if mode=='identity':obs['contracts'][0]['security_id']='different'
            if mode=='expiry':obs['expiry']='2099-01-01'
            if mode=='window':obs['from']=(n-timedelta(minutes=7)).isoformat()
            if mode=='stale':n+=timedelta(seconds=16)
            if mode=='future':n-=timedelta(seconds=1)
            if mode=='missing':option['observations']={}
            if mode=='zero_iv':option['contracts'][0]['iv']=0
            if mode=='delta':option['contracts'][0]['delta']=-.5
            if mode=='gamma':option['contracts'][0]['gamma']=None
            if mode=='theta':option['contracts'][0]['theta']=2
            if mode=='vega':option['contracts'][0]['vega']=-1
            if mode=='end':obs['to']=(n-timedelta(seconds=2)).isoformat()
            if mode=='source':option['source_at']=(n-timedelta(seconds=16)).isoformat()
            result=review(option,n)
            self.assertFalse(result['contracts'] and result['contracts'][0]['buying_ok'],mode)

    def test_relative_change_at_low_iv_and_zero_change(self):
        r,c,n=fixture();option=r.market_view['option_watch']
        option['contracts'][0]['iv']=2.2
        option['observations']['contracts'][0]['iv_change']=.3
        self.assertEqual(review(option,n)['contracts'][0]['iv_state'],'RAPID IV RISE')
        option['observations']['contracts'][0]['iv_change']=0
        self.assertTrue(review(option,n)['contracts'][0]['buying_ok'])

    def test_telegram_precision_and_size_with_full_context(self):
        r,c,n=fixture();option=r.market_view['option_watch']
        option['contracts'][0]['gamma']=.000567
        buying=assess(r,c,True,n)
        level=r.level_watch['5']
        level['events']=[dict(minutes=5,name='<>&'*1000,state='CLOSED ABOVE',price=25000)]*20
        level['iv_events']=[dict(side=s,state='RAPID IV FALL',previous='RAPID IV RISE') for s in ('CE','PE')]
        for key in ('support','resistance'):level[key]=[dict(name='<>&'*1000,price=25000)]*2
        buying['oi_leaders']={s:[dict(strike=25000,oi=10000000)]*2 for s in ('CE','PE')}
        buying['reasons']=['<>&'*1000]*20
        obs=option['observations'];obs['seconds']=300
        for item in obs['contracts']:item.update(oi_change=100000,ltp_change=15,volume={'added':1000000,'rate_ratio':1.5,'trend':'INCREASING'})
        event=dict(kind='LEVEL WATCH',symbol='NIFTY',observed_at=n.isoformat(),buying_watch=buying,level_watch=level,preview=True)
        message=telegram_payload(event,'')['text']
        self.assertIn('Gamma 0.000567',message)
        self.assertIn('Theta -1',message)
        self.assertIn('Vega 2',message)
        self.assertIn('time unit unverified',message)
        self.assertLess(len(message),4096)

    def test_iv_transition_is_coalesced_without_price_cross(self):
        from copy import deepcopy
        from app.services.notifications import ChangeDetector
        from test_notifications import snapshot,NOW
        first=snapshot();at=NOW+timedelta(minutes=5)
        contract=dict(side='CE',strike=100,security_id='1',expiry='2026-09-29',iv_state='IV LITTLE CHANGED')
        first.research.buying_watch={'signal':'WAIT','greek_review':{'contracts':[contract]}}
        detector=ChangeDetector();self.assertEqual(detector.evaluate(first,NOW),[])
        nxt=deepcopy(first);nxt.research.frames[0].as_of=at
        nxt.research.level_watch={'5':dict(status='READY',as_of=at.isoformat(),events=[])}
        nxt.research.buying_watch['greek_review']['contracts'][0]['iv_state']='RAPID IV FALL'
        events=detector.evaluate(nxt,at)
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['kind'],'LEVEL WATCH')
        self.assertEqual(events[0]['level_watch']['iv_events'][0]['state'],'RAPID IV FALL')
        self.assertEqual(detector.evaluate(nxt,at),[])
        # Switching ATM contract cannot be described as an IV state transition.
        nxt.research.frames[0].as_of+=timedelta(minutes=5)
        nxt.research.level_watch['5']['as_of']=nxt.research.frames[0].as_of.isoformat()
        nxt.research.buying_watch['greek_review']['contracts'][0].update(security_id='new',iv_state='RAPID IV RISE')
        self.assertEqual(detector.evaluate(nxt,at+timedelta(minutes=5)),[])
