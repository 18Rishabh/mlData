import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.options_decision import market_options_readiness


class OptionsReadinessTests(unittest.TestCase):
    def test_contract_is_fail_closed_and_returns_independent_results(self):
        result = market_options_readiness()
        self.assertEqual(result['state'], 'DATA_BLOCKED')
        self.assertEqual(result['scope'], 'MARKET_OPTIONS_CAPABILITY')
        self.assertGreaterEqual(len(result['reason_codes']), 4)
        for name in ('entry', 'contract', 'risk_plan', 'probability'):
            self.assertIsNone(result[name])
        self.assertFalse(result['market_paper_available'])
        self.assertFalse(result['live_order_execution'])
        result['reason_codes'].clear()
        self.assertTrue(market_options_readiness()['reason_codes'])

    def test_status_exposes_same_block_without_enabling_actions(self):
        app = FastAPI()
        app.include_router(router)
        with TestClient(app) as client:
            response = client.get('/api/v1/options-lab')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        body = response.json()
        self.assertEqual(body['market_readiness'], market_options_readiness())
        self.assertFalse(body['market_paper_available'])
        self.assertFalse(body['live_order_execution'])
