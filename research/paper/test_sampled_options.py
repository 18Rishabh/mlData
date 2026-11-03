import unittest
from datetime import datetime,timedelta,timezone
from sampled_options import study_event,summary

class SampledOptionsTests(unittest.TestCase):
    def fixture(self):
        now=datetime(2026,10,5,5,0,tzinfo=timezone.utc)
        event={'id':'1','symbol':'NIFTY','kind':'SETUP CONFIRMED','created_at':now.isoformat(),'setup':{'direction':'UP'}}
        row={'strike':25000,'ce_security_id':'123','ce_bid':99,'ce_ask':101,'ce_bid_quantity':50,'ce_ask_quantity':50}
        first={'received_at':(now+timedelta(seconds=30)).isoformat(),'expiry':'2026-10-06','spot':25001,'rows':[row]}
        def lookup(symbol,at,expiry):
            if expiry is None:return first
            return {**first,'received_at':at.isoformat(),'rows':[{**row,'ce_bid':110,'ce_ask':111}]}
        return event,first,lookup

    def test_uses_ask_to_bid_and_fixed_exact_contract(self):
        e,first,lookup=self.fixture();r=study_event(e,lookup)
        self.assertEqual(r['15']['change_per_unit'],9)
        self.assertEqual(r['entry_ask'],101)
        self.assertEqual(summary([r])['15']['hypothetical_extra_cost_per_unit']['5']['median_after_allowance'],4)

    def test_missing_or_old_start_is_not_backfilled(self):
        e,first,lookup=self.fixture()
        self.assertEqual(study_event(e,lambda *a:None)['15']['status'],'missing_start')
        first['received_at']=e['created_at'].replace('05:00','04:59')
        self.assertEqual(study_event(e,lookup)['15']['status'],'missing_start')

    def test_no_contract_switch_or_zero_quote_substitution(self):
        e,first,lookup=self.fixture()
        def bad(symbol,at,expiry):
            result=lookup(symbol,at,expiry)
            if expiry:result['rows'][0]['ce_security_id']='456'
            return result
        self.assertEqual(study_event(e,bad)['15']['status'],'contract_mismatch')
        first['rows'][0]['ce_ask_quantity']=0
        self.assertEqual(study_event(e,lookup)['15']['status'],'invalid_entry_book')

    def test_expiry_and_session_censoring(self):
        e,first,lookup=self.fixture();first['expiry']='2026-10-05'
        self.assertEqual(study_event(e,lookup)['15']['status'],'expiry_day_or_expired')
        first['expiry']='2026-10-06';e['created_at']='2026-10-05T09:55:00+00:00';first['received_at']=e['created_at']
        self.assertEqual(study_event(e,lookup)['15']['status'],'session_censored')

    def test_put_contract_and_unavailable_direction(self):
        e,first,lookup=self.fixture();e['setup']['direction']='DOWN'
        self.assertEqual(study_event(e,lookup)['15']['status'],'contract_id_missing')
        e['setup']['direction']=None
        self.assertEqual(study_event(e,lookup)['15']['status'],'direction_unavailable')
