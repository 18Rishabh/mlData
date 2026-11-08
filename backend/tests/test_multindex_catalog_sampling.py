from copy import deepcopy
from types import SimpleNamespace
import unittest

from app.services.options_quotes import ExactQuoteSampler
from test_options_quotes import multi_metadata, metadata, seed
from test_options_catalog import NOW


class CatalogSamplingIsolationTests(unittest.TestCase):
    def test_added_index_metadata_cannot_change_nifty_selection_or_future(self):
        catalog=metadata()
        sampler=ExactQuoteSampler(None,catalog,None)
        original=sampler.select(seed(),NOW)
        for record in list(catalog.records.values()):
            bank=deepcopy(record);bank.update(symbol='BANKNIFTY',security_id='8'+record['security_id'])
            catalog.records[bank['security_id']]=bank
            sensex=deepcopy(record);sensex.update(symbol='SENSEX',exchange='BSE',segment='BSE_FNO')
            catalog.records['BSE_FNO:'+record['security_id']]=sensex
        self.assertEqual(sampler.select(seed(),NOW),original)

    def test_selection_is_exact_and_index_specific_for_expanded_catalog(self):
        catalog=multi_metadata()
        sampler=ExactQuoteSampler(None,catalog,None)
        for symbol in ('NIFTY','BANKNIFTY','SENSEX'):
            selected=sampler.select(seed(symbol=symbol),NOW)
            self.assertEqual({row['symbol'] for row in selected},{symbol})
            self.assertEqual(len(selected),7)
