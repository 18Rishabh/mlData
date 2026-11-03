import unittest
from app.services.dhan_provider import DhanProvider

class LiquidityParsing(unittest.TestCase):
    def test_contract_quotes_survive_normalization_and_absent_side_stays_unknown(self):
        payload={'data':{'last_price':25000,'oc':{'25000':{'ce':{
            'security_id':123,'top_bid_price':100,'top_ask_price':102,
            'top_bid_quantity':0,'top_ask_quantity':75}}}}}
        row=DhanProvider.parse_chain(payload,'NIFTY','2026-09-24').rows[0]
        self.assertEqual(row.ce_security_id,'123')
        self.assertEqual(row.ce_bid,100)
        self.assertEqual(row.ce_ask,102)
        self.assertEqual(row.ce_bid_quantity,0)
        self.assertEqual(row.ce_ask_quantity,75)
        self.assertIsNone(row.pe_bid)
        self.assertIsNone(row.pe_security_id)
