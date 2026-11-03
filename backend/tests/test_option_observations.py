import unittest
import tempfile
from pathlib import Path
from datetime import timedelta
from test_option_watch import sample
from app.services.option_watch import option_watch
from app.services.option_observations import observe
from app.services.history_store import SnapshotStore
from app.services.telegram_format import telegram_payload


class ObservationTests(unittest.TestCase):
    def test_unavailable_reasons_distinguish_missing_stale_and_changed_contract(self):
        c,old,n=self.fixture()
        self.assertIn('No recorded comparison',observe(c,None,n,True)['reason'])
        self.assertIn('stale',observe(c,old,n+timedelta(seconds=16),True)['reason'])
        old['rows'][0].update(ce_security_id='changed',pe_security_id='changed')
        self.assertIn('contract IDs',observe(c,old,n,True)['reason'])

    def fixture(self):
        c, v, u, n = sample()
        old = c.model_dump(mode="json")
        old['received_at'] = (n-timedelta(minutes=5)).isoformat()
        old['rows'][0].update(ce_oi=1000, ce_ltp=9, ce_iv=14, pe_oi=0)
        return c, old, n

    def test_measured_changes_and_zero_baseline(self):
        c, old, n = self.fixture()
        o = observe(c, old, n, True)
        self.assertEqual(o['status'], 'READY')
        self.assertEqual(o['contracts'][0]['oi_change'], 200)
        self.assertEqual(o['contracts'][0]['oi_pct'], 20)
        self.assertEqual(o['contracts'][0]['ltp_change'], 1)
        self.assertEqual(o['contracts'][0]['iv_change'], 1)
        self.assertIsNone(o['contracts'][1]['oi_pct'])
        self.assertEqual(o['contracts'][1]['oi_change'], 900)
        self.assertNotIn('signal', o)

    def test_gaps_staleness_identity_and_missing(self):
        for mode in ['stale','future','gap','too_short','day','expiry','identity','missing','quality']:
            with self.subTest(mode=mode):
                c, old, n = self.fixture()
                if mode == 'stale': n += timedelta(seconds=16)
                if mode == 'future': n -= timedelta(seconds=1)
                if mode == 'gap': old['received_at'] = (n-timedelta(seconds=361)).isoformat()
                if mode == 'too_short': old['received_at'] = (n-timedelta(seconds=299)).isoformat()
                if mode == 'day': old['received_at'] = (n-timedelta(days=1)).isoformat()
                if mode == 'expiry': old['expiry']='2099-01-01'
                if mode == 'identity':
                    old['rows'][0].update(ce_security_id='wrong', pe_security_id=None)
                if mode == 'missing': old = None
                self.assertEqual(observe(c, old, n, mode != 'quality')['status'], 'UNAVAILABLE')

    def test_missing_field_not_zero(self):
        c, old, n = self.fixture()
        old['rows'][0]['ce_oi'] = None
        o = observe(c, old, n, True)
        self.assertIsNone(o['contracts'][0]['oi_change'])
        self.assertEqual(o['contracts'][0]['ltp_change'], 1)

    def test_telegram_context(self):
        c, old, n = self.fixture()
        _, v, _, _ = sample()
        v['option_watch']=option_watch(c,v,True,n)
        v['option_watch']['observations']=observe(c,old,n,True)
        event={'market_view':v,'observed_at':n.isoformat(),'symbol':'NIFTY'}
        output=telegram_payload(event, '')['text']
        self.assertIn('Observed option changes',output)
        self.assertIn('300s', output)
        self.assertNotIn('short covering', output.lower())
        for key in ('supporting','opposing','missing'):v[key]=['<>&"'*1000]*4
        for path in v['paths']:path['text']='<>&"'*1000
        v['invalidation']='<>&"'*1000;event['message']='<>&"'*1000
        self.assertLess(len(telegram_payload(event,'')['text']),4096)


class BaselineTests(unittest.IsolatedAsyncioTestCase):
    async def test_tight_prior_only_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            store=SnapshotStore(str(Path(folder)/'history.db'))
            await store.open()
            c, _, _, n=sample()
            for seconds in [370, 330, 270]:
                await store.record('dhan',c.model_copy(update={'received_at':n-timedelta(seconds=seconds)}))
            old=await store.observation_baseline('dhan',c)
            self.assertEqual(old['received_at'], (n-timedelta(seconds=330)).isoformat().replace('+00:00','Z'))
            self.assertIsNone(await store.observation_baseline('other',c))
