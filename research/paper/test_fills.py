import unittest
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from journal import Intent
from fills import Quote, simulate


class FillTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 9, 22, 4, tzinfo=timezone.utc)
        self.intent = Intent('event', 'fixture', 'fake', 'NIFTY', '2026-09-29', 'CE', 'BUY', 20, 10, '102')
        self.quote = Quote('fake','NIFTY','2026-09-29','CE',self.start+timedelta(seconds=1),self.start+timedelta(seconds=1),'99','100',30,15)
        self.args = dict(submitted_at=self.start,now=self.start+timedelta(seconds=2),latency_ms=500,max_age_ms=1500,adverse_slippage='1',fee_per_unit='0.1')

    def test_partial_price_and_cost(self):
        result=simulate(self.intent,self.quote,**self.args)
        self.assertEqual((result['status'],result['quantity'],result['remaining'],result['price'],result['fee']),('PARTIAL',10,10,'101','1.0'))

    def test_sell_and_limit(self):
        intent=replace(self.intent,action='SELL',limit_price='98')
        self.assertEqual(simulate(intent,self.quote,**self.args)['price'],'98')
        self.assertEqual(simulate(replace(intent,limit_price='99'),self.quote,**self.args)['quantity'],0)
        self.assertEqual(simulate(replace(self.intent,limit_price='100'),self.quote,**self.args)['quantity'],0)

    def test_invalid_stale_mismatch_and_latency(self):
        for quote in (replace(self.quote,security_id='other'),replace(self.quote,bid='101'),replace(self.quote,ask=None),replace(self.quote,ask_quantity=None),replace(self.quote,ask_quantity=9),replace(self.quote,source_at=self.start-timedelta(seconds=1))):
            with self.subTest(quote=quote):
                self.assertEqual(simulate(self.intent,quote,**self.args)['quantity'],0)
        self.assertEqual(simulate(self.intent,self.quote,**{**self.args,'max_age_ms':500})['reason'],'STALE_QUOTE')
        self.assertEqual(simulate(self.intent,self.quote,**{**self.args,'latency_ms':1500})['reason'],'LATENCY_NOT_ELAPSED')

    def test_configuration_not_silently_defaulted(self):
        for args in ({'adverse_slippage':'NaN'},{'fee_per_unit':'-1'},{'now':datetime(2026,9,22)},{'latency_ms':True}):
            with self.subTest(args=args),self.assertRaises(ValueError):
                simulate(self.intent,self.quote,**{**self.args,**args})
