import unittest
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace as NS
from app.services.buying_watch import assess
from app.services.option_observations import observe
from app.services.telegram_format import telegram_payload
from test_option_watch import sample
from app.services.option_watch import option_watch


def fixture(side='CE'):
    chain,view,_,now=sample()
    # IV consistent with the fixture's 5-point ATR on a ~100 index, so the break-even check can pass.
    chain.rows[0].ce_iv=chain.rows[0].pe_iv=200
    up=side=='CE'
    values=dict(DEMA10=104 if up else 96,DEMA20=103 if up else 97,DEMA50=102 if up else 98)
    watch=dict(status='READY',as_of=now.isoformat(),close=105 if up else 95,values=values,
               support=[dict(name='PDL',price=80)],resistance=[dict(name='PDH',price=120)],events=[])
    view.update(status='READY',phase='SUPPORTED',direction='UP' if up else 'DOWN',
                option_watch=dict(status='READY',signal=side+' WATCH',received_at=now.isoformat(),expiry=chain.expiry))
    view['signal_quality']={'tone':'bull' if up else 'bear'}
    view['option_watch']=option_watch(chain,view,True,now)
    view['option_watch']['observations']=dict(status='READY',expiry=chain.expiry,
        **{'from':(now-timedelta(minutes=5)).isoformat(),'to':now.isoformat()},
        contracts=[dict(side=s,strike=100,security_id=i,iv_change=.05) for s,i in [('CE','1'),('PE','2')]])
    setup=dict(id='test',state='CONFIRMED',direction='UP' if up else 'DOWN',observed_at=now,
               trigger=104 if up else 96,invalidation=100,next_level=120 if up else 80)
    research=NS(market_view=view,level_watch={'5':watch,'15':deepcopy(watch)},
                frames=[NS(minutes=5,adx14=25,rsi14=60 if up else 40,atr14=5)],setups=[setup])
    return research,chain,now


class BuyingTests(unittest.TestCase):
    def test_mixed_entry_does_not_claim_valid_greeks_are_missing(self):
        r,c,n=fixture()
        r.level_watch['5']['values']['DEMA10']=99
        r.frames.append(NS(minutes=15,direction='DOWNTREND',history_complete=True,as_of=n))
        result=assess(r,c,True,n)
        self.assertEqual(result['signal'],'WAIT')
        self.assertEqual(result['market_direction'],'DOWNTREND')
        self.assertIn('Greeks and IV change',result['not_assessed'])
        self.assertNotIn('Greeks and IV change',[v['name'] for v in result['checks']])
        self.assertEqual(len(result['greek_review']['contracts']),2)
        self.assertFalse(any('contract assessment unavailable' in v for v in result['reasons']))
        r.frames[-1].as_of=n-timedelta(hours=1)
        self.assertEqual(assess(r,c,True,n)['market_direction'],'UNAVAILABLE')

    def test_ce_pe_and_no_oi_directional_score(self):
        for side in ('CE','PE'):
            r,c,n=fixture(side);result=assess(r,c,True,n)
            self.assertEqual(result['signal'],side+' WATCH',result['reasons'])
            self.assertEqual(result['setup']['id'],'test')
            c.rows[0].ce_oi=9999999
            self.assertEqual(assess(r,c,True,n)['signal'],side+' WATCH')
            self.assertNotIn('probability',result)

    def test_break_even_check_passes_with_realistic_move(self):
        r,c,n=fixture('CE');result=assess(r,c,True,n)
        risk=result['entry_risk']
        self.assertTrue(risk['passed'])
        self.assertLess(risk['required_move_points'],risk['typical_move_points'])
        self.assertIn('Required move vs typical move',[x['name'] for x in result['checks']])

    def test_break_even_check_blocks_when_typical_move_is_small(self):
        r,c,n=fixture('CE')
        c.rows[0].ce_iv=c.rows[0].pe_iv=15
        r.market_view['option_watch']=option_watch(c,r.market_view,True,n)
        r.market_view['option_watch']['observations']=fixture('CE')[0].market_view['option_watch']['observations']
        result=assess(r,c,True,n)
        self.assertEqual(result['signal'],'WAIT')
        self.assertFalse(result['entry_risk']['passed'])
        self.assertTrue(any('break even' in x for x in result['reasons']))

    def test_break_even_check_fails_closed_when_quote_missing(self):
        r,c,n=fixture('CE')
        r.market_view['option_watch']['contracts'][0].update(bid=None,ask=None)
        result=assess(r,c,True,n)
        self.assertEqual(result['signal'],'WAIT')
        self.assertEqual(result['entry_risk']['status'],'INSUFFICIENT DATA')
        self.assertTrue(any('Break-even check unavailable' in x for x in result['reasons']))

    def test_blockers(self):
        for mode in ('dema','higher','adx','rsi','extension','room','missing_ref','setup','option','short_conflict','stale','quality','warmup','trigger'):
            with self.subTest(mode=mode):
                r,c,n=fixture()
                if mode=='dema':r.level_watch['5']['values']['DEMA10']=99
                if mode=='higher':r.level_watch['15']['values']['DEMA50']=None
                if mode=='adx':r.frames[0].adx14=17
                if mode=='rsi':r.frames[0].rsi14=75
                if mode=='extension':r.frames[0].atr14=.5
                if mode=='room':r.level_watch['5']['resistance'][0]['price']=106
                if mode=='missing_ref':r.level_watch['5']['resistance']=[]
                if mode=='setup':r.setups=[]
                if mode=='option':r.market_view['option_watch']['signal']='WAIT'
                if mode=='short_conflict':r.market_view['short_term']={'conflicts_with_broader':True}
                if mode=='stale':n+=timedelta(seconds=16)
                if mode=='warmup':r.level_watch['5']['values']['DEMA50']=None
                if mode=='trigger':r.setups[0]['trigger']=106
                result=assess(r,c,mode!='quality',n)
                self.assertEqual(result['signal'],'WAIT')
                self.assertTrue(result['reasons'])

    def test_full_message_bounded_and_invalidation_overrides_ce(self):
        r,c,n=fixture();buying=assess(r,c,True,n)
        buying['reasons']=['<>&'*1000]*20
        for key in ('support','resistance'):
            r.level_watch['5'][key]=[dict(name='<>&'*1000,price=25000)]*2
        buying['options']['observations']=dict(status='READY',seconds=300,**{'from':(n-timedelta(minutes=5)).isoformat(),'to':n.isoformat()},
                contracts=[dict(strike=25000,side=s,oi_change=3000,ltp_change=4,iv_change=.2,
                    volume=dict(added=40000,rate_ratio=1.8,trend='INCREASING')) for s in ('CE','PE')])
        event=dict(symbol='NIFTY',kind='LEVEL WATCH',observed_at=n.isoformat(),buying_watch=buying,level_watch=r.level_watch['5'])
        message=telegram_payload(event,'')['text']
        self.assertIn('50: 102.00',message)
        self.assertIn('OI change +3,000',message)
        self.assertIn('Activity rate: increasing',message)
        from app.services.telegram_index import units
        self.assertLessEqual(units(message),4000)
        self.assertIn('&lt;',message)
        event.update(kind='SETUP INVALIDATED',setup={'trigger':104,'invalidation':100})
        msg=telegram_payload(event,'')['text']
        self.assertIn('SETUP INVALIDATED',msg.splitlines()[0])
        self.assertNotIn('CE WATCH',msg)


class VolumeTests(unittest.TestCase):
    def fixture(self):
        c,_,_,n=sample();c.rows[0].ce_volume=500
        baseline=c.model_dump(mode='json');baseline['received_at']=(n-timedelta(minutes=5)).isoformat();baseline['rows'][0]['ce_volume']=300
        earlier=deepcopy(baseline);earlier['received_at']=(n-timedelta(minutes=10)).isoformat();earlier['rows'][0]['ce_volume']=200
        return c,baseline,earlier,n

    def test_rates_and_zero(self):
        c,b,e,n=self.fixture()
        def volume():return observe(c,b,n,True,e)['contracts'][0]['volume']
        self.assertEqual(volume()['rate_ratio'],2)
        self.assertEqual(volume()['trend'],'INCREASING')
        c.rows[0].ce_volume=310
        self.assertEqual(volume()['trend'],'DECREASING')
        c.rows[0].ce_volume=300;e['rows'][0]['ce_volume']=300
        self.assertEqual(volume()['trend'],'NO ADDED VOLUME')
        self.assertIsNone(volume()['rate_ratio'])
        c.rows[0].ce_volume=400
        self.assertEqual(volume()['trend'],'NEW ACTIVITY')

    def test_missing_reset_changed_contract_expiry_gap_and_day(self):
        for mode in ('missing','reset','old_reset','identity','expiry','gap','day','source'):
            c,b,e,n=self.fixture()
            if mode=='missing':e=None
            if mode=='reset':c.rows[0].ce_volume=50
            if mode=='old_reset':e['rows'][0]['ce_volume']=999
            if mode=='identity':e['rows'][0]['ce_security_id']='other'
            if mode=='expiry':e['expiry']='2099-01-01'
            if mode=='gap':e['received_at']=(n-timedelta(minutes=12)).isoformat()
            if mode=='day':e['received_at']=(n-timedelta(days=1)).isoformat()
            if mode=='source':e['source_at']=(n-timedelta(minutes=20)).isoformat()
            vol=observe(c,b,n,True,e)['contracts'][0]['volume']
            self.assertIsNone(vol['rate_ratio'],mode)
            self.assertEqual(vol['trend'],'UNAVAILABLE',mode)
