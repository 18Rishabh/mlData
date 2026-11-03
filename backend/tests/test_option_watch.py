from datetime import timedelta
from copy import deepcopy
import unittest
from app.models.schemas import OptionChainResponse, OptionRow, Greeks
from app.services.option_watch import option_watch
from app.services.telegram_format import telegram_payload
from test_market_view import fixture
from app.services.market_view import assess_market


def sample():
    i,r,q,n=fixture();v=assess_market(i,r,q,n)
    row=OptionRow(strike=100,ce_security_id='1',pe_security_id='2',
        ce_bid=9.9,ce_ask=10,ce_bid_quantity=10,ce_ask_quantity=10,
        pe_bid=9.9,pe_ask=10,pe_bid_quantity=10,pe_ask_quantity=10,
        ce_ltp=10,pe_ltp=10,ce_previous_close=9,pe_previous_close=11,
        ce_oi=1200,ce_prev_oi=1000,pe_oi=900,pe_prev_oi=1000,ce_iv=15,pe_iv=16,
        ce_greeks=Greeks(delta=.5,gamma=.01,theta=-1,vega=2),
        pe_greeks=Greeks(delta=-.5,gamma=.01,theta=-1,vega=2))
    chain=OptionChainResponse(symbol='NIFTY',spot=101,expiry='2026-09-29',rows=[row],received_at=n)
    return chain,v,True,n


class WatchTests(unittest.TestCase):
    def test_ce_pe_and_no_extra_probability(self):
        c,v,u,n=sample();w=option_watch(c,v,u,n)
        self.assertEqual(w['signal'],'CE WATCH')
        self.assertEqual(w['contracts'][0]['oi_change'],200)
        self.assertIsNone(w['source_at'])
        self.assertNotIn('score',w)
        v.update(direction='DOWN',signal_quality={'tone':'bear'})
        self.assertEqual(option_watch(c,v,u,n)['signal'],'PE WATCH')

    def test_chop_early_and_extended_withhold_watch(self):
        for phase in ('SIDEWAYS / MIXED','EARLY WATCH','WAIT / RETEST'):
            c,v,u,n=sample();v['phase']=phase
            self.assertEqual(option_watch(c,v,u,n)['signal'],'WAIT')

    def test_stale_future_expired_and_missing_history_withhold(self):
        for mode in ('receipt_old','receipt_future','source_old','source_future','view_old','quality','expired','bad_expiry'):
            c,v,u,n=sample()
            if mode=='receipt_old':c.received_at-=timedelta(seconds=16)
            if mode=='receipt_future':c.received_at+=timedelta(seconds=1)
            if mode=='source_old':c.source_at=n-timedelta(seconds=16)
            if mode=='source_future':c.source_at=n+timedelta(seconds=1)
            if mode=='view_old':v['as_of']=(n-timedelta(seconds=91)).isoformat()
            if mode=='quality':u=False
            if mode=='expired':c.expiry='2026-09-23'
            if mode=='bad_expiry':c.expiry='unknown'
            w=option_watch(c,v,u,n)
            self.assertEqual(w['status'],'UNAVAILABLE',mode)
            self.assertEqual(w['contracts'],[])

    def test_missing_crossed_wide_quotes_and_greeks_never_pass(self):
        for field,value in [('ce_bid',None),('ce_bid',11),('ce_ask',15),('ce_ask_quantity',0),
                            ('ce_prev_oi',None),('ce_iv',None),('ce_security_id',None)]:
            c,v,u,n=sample();setattr(c.rows[0],field,value)
            self.assertEqual(option_watch(c,v,u,n)['signal'],'WAIT',field)
        for field,value in [('delta',-.5),('delta',.1),('gamma',-1),('theta',1),('vega',None)]:
            c,v,u,n=sample();setattr(c.rows[0].ce_greeks,field,value)
            self.assertEqual(option_watch(c,v,u,n)['signal'],'WAIT',field)
        c,v,u,n=sample();c.expiry=n.date().isoformat()
        self.assertEqual(option_watch(c,v,u,n)['signal'],'WAIT')

    def test_zero_oi_is_observed_and_unknown_basis_is_not_intraday(self):
        c,v,u,n=sample();c.rows[0].ce_prev_oi=0
        self.assertEqual(option_watch(c,v,u,n)['contracts'][0]['oi_change'],1200)
        c.oi_change_basis='unknown'
        self.assertIsNone(option_watch(c,v,u,n)['contracts'][0]['oi_change'])

    def test_telegram_context_and_worst_case_budget(self):
        c,v,u,n=sample();v['option_watch']=option_watch(c,v,u,n)
        event={'symbol':'NIFTY','kind':'MARKET VIEW','market_view':v,'observed_at':n.isoformat()}
        text=telegram_payload(event,'')['text']
        self.assertIn('CE WATCH',text);self.assertIn('theta',text);self.assertIn('vs previous day',text)
        for key in ('supporting','opposing','missing'):v[key]=['<>&"'*1000]*4
        for path in v['paths']:path['text']='<>&"'*1000
        v['invalidation']='<>&"'*1000;event['message']='<>&"'*1000
        self.assertLess(len(telegram_payload(event,'')['text']),4096)
