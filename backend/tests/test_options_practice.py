from pathlib import Path
import tempfile
import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import router
from app.services.options_practice import OptionsPractice
from app.services.options_simulation import DEFAULTS

HEADERS = {'Origin':'http://testserver', 'X-Desk-Paper':'1'}


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'practice.sqlite3'
        app = FastAPI();app.include_router(router)
        app.state.options_practice = OptionsPractice(self.path)
        self.client = TestClient(app);self.addCleanup(self.client.close)

    def create(self, **changes):
        return self.client.post('/api/v1/options-practice/create', headers=HEADERS,
                                json={'config':{**DEFAULTS, **changes},'assumptions_accepted':True})

    def step(self, initial_revision, initial_action, **changes):
        body = dict(request_id='r'+str(initial_revision),revision=initial_revision,action=initial_action,symbol='BANKNIFTY',
                    side='PE',stop=102,target=156,assumptions_accepted=True)
        body.update(changes)
        return self.client.post('/api/v1/options-practice/step',headers=HEADERS,json=body)

    def test_read_does_not_create_and_complete_flow_exports_verified_history(self):
        self.assertIsNone(self.client.get('/api/v1/options-practice').json()['account'])
        self.assertFalse(self.path.exists())
        created = self.create();self.assertEqual(created.status_code,200)
        self.assertEqual(created.headers['cache-control'],'no-store')
        reserved = self.step(0,'reserve');self.assertEqual(reserved.status_code,200)
        self.assertTrue(reserved.json()['account']['summary']['pending_entry'])
        self.assertEqual(self.step(1,'next').json()['account']['summary']['action'],'HOLD')
        closed = self.step(2,'target').json()['account']
        self.assertEqual(closed['state']['closed'][0]['reason'],'TARGET')
        exported = self.client.get('/api/v1/options-practice/export')
        self.assertEqual(exported.status_code,200)
        self.assertTrue(exported.json()['verification']['verified'])
        self.assertEqual(exported.json()['verification']['commands_verified'],3)
        self.assertEqual(OptionsPractice(self.path).status()['account'],closed)

    def test_origin_acknowledgement_and_body_limits(self):
        body = {'config':DEFAULTS,'assumptions_accepted':True}
        self.assertEqual(self.client.post('/api/v1/options-practice/create',json=body).status_code,403)
        self.assertEqual(self.client.post('/api/v1/options-practice/create',headers={**HEADERS,'Origin':'https://other.example'},json=body).status_code,403)
        self.assertEqual(self.client.post('/api/v1/options-practice/create',headers=HEADERS,json={**body,'assumptions_accepted':False}).status_code,422)
        self.assertEqual(self.client.post('/api/v1/options-practice/create',headers=HEADERS,content='x'*9000).status_code,413)
        self.assertFalse(self.path.exists())

    def test_creation_is_idempotent_and_cannot_reset_saved_risk(self):
        self.create();self.step(0,'reserve')
        self.assertEqual(self.create().json()['account']['revision'],1)
        self.assertEqual(self.create(capital=200000).status_code,409)
        self.assertEqual(self.step(0,'reserve').status_code,200)
        self.assertEqual(self.step(0,'reserve',request_id='different').status_code,409)

    def test_gap_and_missing_bid_never_fabricate_exit(self):
        self.create();self.step(0,'reserve');self.step(1,'next')
        self.assertEqual(self.step(2,'gap').json()['account']['summary']['action'],'EXIT_PENDING')
        blocked = self.step(3,'missing').json()['account']
        self.assertEqual(blocked['state']['closed'],[])
        self.assertIsNone(blocked['summary']['mark'])
        recovered = self.step(4,'next').json()['account']
        self.assertEqual(recovered['state']['closed'][0]['reason'],'MONITORING_GAP')

    def test_unconfigured_and_invalid_inputs_fail_without_mutation(self):
        self.assertEqual(self.step(0,'reserve').status_code,422)
        self.create()
        for changes in ({'revision':True},{'symbol':'OTHER'},{'side':'SELL'},{'action':'order'},{'stop':None}):
            self.assertEqual(self.step(0,'reserve',**changes).status_code,422)
        self.assertEqual(self.client.get('/api/v1/options-practice').json()['account']['revision'],0)
        self.client.app.state.options_practice = None
        self.assertEqual(self.client.get('/api/v1/options-practice').status_code,503)
