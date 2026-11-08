from copy import deepcopy
from datetime import datetime, timedelta
import unittest

from app.services.market_data import IST
from app.services.options_qualification import new_qualification, observe_qualification, qualification_report

NOW = datetime(2026,11,9,10,0,tzinfo=IST)


def fixture(symbol='NIFTY'):
    metadata = dict(security_id='101',symbol=symbol,instrument='OPTIDX',exchange='BSE' if symbol=='SENSEX' else 'NSE',
                    segment='BSE_FNO' if symbol=='SENSEX' else 'NSE_FNO',underlying_security_id='13',
                    expiry='2026-11-12',side='CE',strike='25000.000',lot_size=25,tick_size_inr='0.05')
    quote = dict(security_id='101',book_source_at=NOW.isoformat(),book_source_time_verified=True,
                 displayed_depth={'buy':[dict(price=100,quantity=25)],'sell':[dict(price=101,quantity=25)]})
    return metadata,quote


class QualificationTests(unittest.TestCase):
    def test_all_indices_remain_blocked_even_with_complete_declared_samples(self):
        for symbol in ('NIFTY','BANKNIFTY','SENSEX'):
            m,q=fixture(symbol); before=deepcopy((m,q)); indexes=new_qualification()
            self.assertEqual(observe_qualification(indexes,[m],[q],NOW),0)
            row=next(r for r in qualification_report(indexes,0,False)['indexes'] if r['symbol']==symbol)
            self.assertEqual(row['option_observations'],1)
            self.assertEqual(row['incomplete_contract_identity'],0)
            self.assertEqual(row['missing_tick_units'],0)
            self.assertEqual(row['state'],'DATA_BLOCKED')
            self.assertFalse(row['market_entry_qualified'])
            self.assertIn('INDEPENDENT_FEED_VALIDATION_INCOMPLETE',row['reason_codes'])
            self.assertEqual((m,q),before)

    def test_trade_and_receipt_clocks_cannot_replace_book_clock(self):
        m,q=fixture();q.pop('book_source_at');q['last_trade_at']=q['received_at']=NOW.isoformat()
        q['book_source_time_verified']=False
        indexes=new_qualification();observe_qualification(indexes,[m],[q],NOW)
        self.assertEqual(indexes['NIFTY']['missing_book_source_time'],1)
        self.assertEqual(indexes['NIFTY']['unverified_book_clock_semantics'],1)

    def test_future_and_unknown_identity_do_not_inflate_option_coverage(self):
        m,q=fixture();m['instrument']='FUTIDX';indexes=new_qualification()
        observe_qualification(indexes,[m],[q],NOW)
        self.assertEqual(indexes['NIFTY']['future_context_observations'],1)
        self.assertEqual(indexes['NIFTY']['option_observations'],0)
        m['symbol']='OTHER'
        self.assertEqual(observe_qualification(indexes,[m],[q],NOW),1)
        self.assertEqual(indexes['BANKNIFTY']['option_observations'],0)

    def test_invalid_book_clocks_quantities_and_contract_metadata_are_counted(self):
        for value in (None,'bad','2026-11-09T10:00:00'):
            m,q=fixture();q['book_source_at']=value;indexes=new_qualification()
            observe_qualification(indexes,[m],[q],NOW)
            self.assertEqual(indexes['NIFTY']['missing_book_source_time'],1)
        for offset in (-6,1):
            m,q=fixture();q['book_source_at']=(NOW+timedelta(seconds=offset)).isoformat();indexes=new_qualification()
            q['displayed_depth']['buy'][0]['quantity']=True
            q['displayed_depth']['sell'][0]['price']=99
            m.update(lot_size=True,tick_size_inr=None,expiry='bad',strike='NaN')
            observe_qualification(indexes,[m],[q],NOW)
            for key in ('stale_or_future_book_source_time','missing_top_quantities','invalid_top_prices',
                        'missing_lot_size','missing_tick_units','incomplete_contract_identity'):
                self.assertEqual(indexes['NIFTY'][key],1,key)

    def test_partial_and_absent_observations_remain_explicit(self):
        result=qualification_report(new_qualification(),2,True)
        self.assertTrue(result['partial'])
        for row in result['indexes']:
            self.assertEqual(row['option_observations'],0)
            self.assertFalse(row['data_observed'])
            self.assertIn('PARTIAL_AUDIT',row['reason_codes'])
            self.assertIn('NO_OPTION_OBSERVATIONS',row['reason_codes'])

    def test_expiry_uses_indian_session_date(self):
        from datetime import timezone
        m,q=fixture();m['expiry']='2026-11-08'
        known=datetime(2026,11,8,20,0,tzinfo=timezone.utc)
        indexes=new_qualification();observe_qualification(indexes,[m],[q],known)
        self.assertEqual(indexes['NIFTY']['incomplete_contract_identity'],1)
