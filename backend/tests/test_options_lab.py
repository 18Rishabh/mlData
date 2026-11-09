import asyncio
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.market_data import IST
from app.services.options_evidence import OptionsEvidence
from app.services.options_simulation import DEFAULTS, SCENARIOS, simulate, new_account, request_entry, step, entry_plan, validate

NOW = datetime(2026, 1, 12, 9, 50, tzinfo=IST)
CONTRACT = dict(source='SYNTHETIC', symbol='SYNTH-NIFTY', security_id='SYN-CE-1', side='CE',
    expiry='2026-01-13', lot_size=25, tick_size=.05)


def book(at=NOW, bid=119, ask=120):
    return dict(security_id='SYN-CE-1', bid=bid, ask=ask, bid_quantity=500, ask_quantity=500,
        book_source_at=at.isoformat(), received_at=at.isoformat())


def opened(config=None):
    state, plan = request_entry(new_account(config or DEFAULTS), CONTRACT, book(), NOW)
    assert plan['eligible']
    return step(state, book(NOW+timedelta(seconds=3)), NOW+timedelta(seconds=3))


class OptionSimulationTests(unittest.TestCase):
    def test_scenarios_both_sides_are_pure_reproducible_and_fabricated(self):
        for side in ('CE', 'PE'):
            for scenario in SCENARIOS:
                if side == 'PE' and scenario == 'iv_crush':
                    continue
                report = simulate(side, scenario, DEFAULTS)
                self.assertEqual(report, simulate(side, scenario, DEFAULTS))
                self.assertEqual(report['classification'], 'SYNTHETIC_TEST')
                self.assertIsNone(report['probability'])
                self.assertIsNone(report['score'])
                self.assertFalse(report['persisted'] or report['telegram_sent'] or report['live_order_execution'])
                json.dumps(report, allow_nan=False)

    def test_target_costs_cash_and_stop_gap_loss(self):
        target = simulate('CE', 'target', DEFAULTS)
        self.assertGreater(target['net_pnl'], 0)
        self.assertEqual(target['net_pnl'], target['account']['realized_pnl'])
        self.assertAlmostEqual(target['account']['cash'], DEFAULTS['capital']+target['net_pnl'], 2)
        trade = target['account']['closed'][0]
        self.assertLess(trade['pnl'], (trade['exit']-trade['entry'])*trade['quantity'])
        stop = simulate('PE', 'stop_gap', DEFAULTS)
        self.assertLess(stop['net_pnl'], -stop['plan']['risk']['planned_loss'])
        self.assertEqual(stop['account']['closed'][0]['reason'], 'STOP')

    def test_no_same_quote_cached_quote_foreign_quote_or_late_fill(self):
        initial = new_account(DEFAULTS)
        pending, _ = request_entry(initial, CONTRACT, book(), NOW)
        self.assertIsNone(initial['pending'])  # pure state transition
        self.assertEqual(step(pending, book(), NOW)['entries'], 0)
        later = NOW+timedelta(seconds=3)
        cached = book(later);cached['book_source_at'] = NOW.isoformat()
        self.assertEqual(step(pending, cached, later)['entries'], 0)
        foreign = book(later);foreign['security_id'] = 'SYN-CE-2'
        self.assertEqual(step(pending, foreign, later)['entries'], 0)
        late = NOW+timedelta(seconds=31)
        state = step(pending, book(late), late)
        self.assertIsNone(state['pending'])
        self.assertEqual(state['events'][-1]['kind'], 'UNFILLED')

    def test_limits_recheck_at_fill_and_never_increase_reservation(self):
        pending, plan = request_entry(new_account(DEFAULTS), CONTRACT, book(), NOW)
        at = NOW+timedelta(seconds=3)
        price_move = book(at, 130, 131)
        state = step(pending, price_move, at)
        self.assertEqual(state['entries'], 0)
        thin = book(at);thin['ask_quantity'] = 1
        self.assertEqual(step(pending, thin, at)['entries'], 0)
        filled = step(pending, book(at, 118, 119), at)
        self.assertLessEqual(filled['position']['quantity'], plan['risk']['quantity'])

    def test_missing_mark_and_insufficient_exit_capacity_are_unresolved(self):
        report = simulate('CE', 'missing_bid', DEFAULTS)
        self.assertIsNone(report['marked_equity'])
        self.assertIsNone(report['net_pnl'])
        self.assertIsNotNone(report['account']['position'])
        self.assertEqual(report['account']['position']['exit_reason'], 'TIME_EXIT')
        state = opened();at = NOW+timedelta(seconds=8);thin = book(at, 160, 161);thin['bid_quantity'] = 1
        state = step(state, thin, at)
        self.assertEqual(state['position']['exit_reason'], 'TARGET')
        self.assertEqual(state['events'][-1]['kind'], 'EXIT_PENDING')
        later = NOW+timedelta(seconds=10)
        state = step(state, book(later, 140, 141), later)
        self.assertLess(state['closed'][0]['exit'], 140)  # never pretend old target was filled

    def test_restart_gap_keeps_position_and_waits_for_actual_later_book(self):
        state = json.loads(json.dumps(opened()))
        at = NOW+timedelta(seconds=90)
        gapped = step(state, book(at, 115, 116), at, gap=True)
        self.assertIsNone(gapped['position']['mark'])
        self.assertEqual(gapped['entries'], 1)
        self.assertFalse(gapped['closed'])
        later = at+timedelta(seconds=3)
        ended = step(gapped, book(later, 110, 111), later)
        self.assertEqual(ended['closed'][0]['reason'], 'MONITORING_GAP')
        self.assertLess(ended['closed'][0]['exit'], 110)
        self.assertTrue(simulate('CE', 'restart_gap', DEFAULTS)['restart_restored'])

    def test_budget_entry_cap_cooldown_and_foreign_contract_gates(self):
        for scenario in ('wide_spread', 'stale', 'risk_cap', 'expiry_day'):
            report = simulate('CE', scenario, DEFAULTS)
            self.assertFalse(report['plan']['eligible'], scenario)
            self.assertEqual(report['account']['entries'], 0)
        cooldown = simulate('CE', 'cooldown', DEFAULTS)
        self.assertIn('cooldown', cooldown['account']['events'][-1]['text'])
        account = new_account(DEFAULTS);account['entries'] = DEFAULTS['max_entries']
        self.assertFalse(entry_plan(account, CONTRACT, book(), NOW)['eligible'])
        foreign = dict(CONTRACT, security_id='REAL123', source='BROKER')
        self.assertFalse(entry_plan(new_account(DEFAULTS), foreign, book(), NOW)['eligible'])
        wins = new_account(DEFAULTS);wins.update(realized_pnl=500, losses_consumed=999)
        self.assertFalse(entry_plan(wins, CONTRACT, book(), NOW)['eligible'])  # wins don't refill budget

    def test_invalid_numbers_quotes_and_assumptions(self):
        for key in DEFAULTS:
            bad = dict(DEFAULTS);bad[key] = float('nan')
            with self.assertRaises(ValueError):validate(bad)
        for value in (None, True, 0, float('inf'), -2):
            q = book();q['bid'] = value
            self.assertFalse(entry_plan(new_account(DEFAULTS), CONTRACT, q, NOW)['eligible'])
        with self.assertRaises(ValueError):simulate('PE', 'iv_crush', DEFAULTS)

    def test_duplicate_and_source_regression_cannot_reprice_or_exit(self):
        state = opened();at = NOW+timedelta(seconds=4)
        good = step(state, book(at, 130, 131), at)
        same = step(good, book(at, 170, 171), at)
        self.assertFalse(same['closed'])
        later = at+timedelta(seconds=1);regressed = book(later, 170, 171);regressed['book_source_at'] = (at-timedelta(seconds=1)).isoformat()
        self.assertFalse(step(good, regressed, later)['closed'])
        self.assertEqual(state['position']['mark'], 119)  # future transitions don't mutate prefix


class OptionEvidenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_dashboard_optional_sink_failure_does_not_break_source_refresh(self):
        from app.services.dashboard import DashboardService
        from app.services.mock_provider import MockMarketProvider
        service = DashboardService(MockMarketProvider(), 'mock')
        sink = NS(observe=Mock(side_effect=OSError('disk failure')), failure=Mock())
        service.options_evidence = sink
        try:
            inputs, _, _, _ = await service._refresh('NIFTY')
            self.assertTrue(inputs.simulated)
            sink.failure.assert_called_once()
        finally:
            await service.close()

    async def test_disabled_and_simulated_inputs_never_create_market_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'capture.db'
            off = OptionsEvidence(path)
            await off.start();self.assertFalse(path.exists());await off.close()
            capture = OptionsEvidence(path, True)
            await capture.start()
            inputs = NS(simulated=True)
            self.assertFalse(capture.observe(inputs, 'dhan'))
            await capture.queue.join()
            self.assertFalse(any(r['kind'] == 'CHAIN_SNAPSHOT' for r in capture.read()))
            self.assertEqual(capture.status()['rejected_simulated'], 1)
            await capture.close()

    async def test_durable_normalized_snapshot_unknown_times_and_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'capture.db'
            capture = OptionsEvidence(path, True)
            await capture.start()
            payload = dict(symbol='NIFTY', expiry='2026-01-13', spot=24000, received_at=NOW.isoformat(), source_at=None, rows=[{'strike':24000, 'ce_security_id':'123', 'ce_oi':None}])
            inputs = NS(simulated=False, chain=NS(symbol='NIFTY', rows=[1], model_dump=Mock(return_value=payload)), quote=NS(model_dump=Mock(return_value={'source_at':None,'received_at':NOW.isoformat(),'spot':24000})))
            self.assertTrue(capture.observe(inputs, 'dhan', NOW))
            self.assertFalse(capture.observe(inputs, 'dhan', NOW))  # bounded capture cadence
            await capture.queue.join()
            rows = capture.read();self.assertEqual(len(rows), 2)
            item = rows[-1];self.assertEqual(item['kind'], 'CHAIN_SNAPSHOT')
            self.assertIsNone(item['payload']['book_source_at'])
            self.assertIsNone(item['payload']['chain']['rows'][0]['ce_oi'])
            self.assertFalse(item['payload']['lot_metadata_verified'])
            self.assertTrue(capture.offer('CHAIN_SNAPSHOT', item['payload'], NOW))
            await capture.queue.join()
            self.assertEqual(len(capture.read()), 2)  # durable content dedup, beyond cadence guard
            await capture.close()
            resumed = OptionsEvidence(path, True);await resumed.start();await resumed.queue.join()
            self.assertEqual(len(resumed.read()), 3)
            self.assertNotEqual(rows[0]['generation'], resumed.read()[-1]['generation'])
            await resumed.close()

    async def test_overflow_gap_and_storage_failure_are_visible_and_recover(self):
        with tempfile.TemporaryDirectory() as folder:
            capture = OptionsEvidence(Path(folder)/'capture.db', True, queue_size=1)
            await capture.start()
            self.assertFalse(capture.offer('CHAIN_SNAPSHOT', {'a':1}))  # start event occupies queue
            await capture.queue.join()
            self.assertEqual(capture.status()['dropped'], 1)
            capture.offer('CHAIN_SNAPSHOT', {'a':2});await capture.queue.join()
            self.assertTrue(any(r['kind'] == 'GAP' for r in capture.read()))
            old = capture.max_bytes;capture.max_bytes = 1
            capture.offer('CHAIN_SNAPSHOT', {'a':3});await capture.queue.join()
            self.assertIsNotNone(capture.error)
            self.assertGreater(capture.pending_drops, 0)
            capture.max_bytes = old
            capture.offer('CHAIN_SNAPSHOT', {'a':4});await capture.queue.join()
            self.assertIsNone(capture.error)
            self.assertEqual(capture.pending_drops, 0)
            await capture.close()

    async def test_unrelated_database_is_not_modified_and_raw_failures_not_exposed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'stock.db'
            with closing(sqlite3.connect(path)) as db, db:db.execute('CREATE TABLE account(secret TEXT)')
            before = path.read_bytes()
            capture = OptionsEvidence(path, True);await capture.start()
            self.assertIsNone(capture.task);self.assertIsNotNone(capture.error)
            self.assertEqual(before, path.read_bytes())
            self.assertNotIn(str(path), json.dumps(capture.status()))


class OptionLabApiTests(unittest.TestCase):
    def test_readonly_status_and_stateless_origin_protected_demo(self):
        app = FastAPI();app.include_router(router)
        with TestClient(app) as client:
            status = client.get('/api/v1/options-lab')
            self.assertEqual(status.status_code, 200)
            self.assertEqual(status.headers['cache-control'], 'no-store')
            self.assertFalse(status.json()['market_paper_available'])
            body = dict(side='CE', scenario='target', config=DEFAULTS, assumptions_accepted=True)
            self.assertEqual(client.post('/api/v1/options-lab/simulate', json=body).status_code, 403)
            headers = {'origin':'http://testserver', 'x-desk-paper':'1'}
            report = client.post('/api/v1/options-lab/simulate', json=body, headers=headers)
            self.assertEqual(report.status_code, 200)
            self.assertFalse(report.json()['persisted'])
            body['assumptions_accepted'] = False
            self.assertEqual(client.post('/api/v1/options-lab/simulate', json=body, headers=headers).status_code, 422)
            self.assertEqual(client.get('/api/v1/options-lab/evidence?limit=6').status_code, 422)
            self.assertEqual(client.get('/api/v1/options-lab/evidence').json()['events'], [])
