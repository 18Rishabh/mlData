from datetime import timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.options_evidence import OptionsEvidence
from app.services.options_quality import build_report
from app.services.options_quotes import project_quote, ExactQuoteSampler
from test_options_catalog import NOW
from test_options_quotes import inputs, metadata


class QualityTests(unittest.TestCase):
    def test_per_index_report_excludes_synthetic_batches_and_never_certifies(self):
        from test_options_qualification import fixture
        m,q=fixture()
        self.save('EXACT_QUOTES', dict(source_kind='SAMPLED_REST',provider='dhan',contract_metadata=[m],quotes=[q]))
        self.save('EXACT_QUOTES', dict(source_kind='SYNTHETIC',provider='mock',contract_metadata=[m],quotes=[q]))
        report=build_report(self.e,NOW.date(),NOW)
        rows={r['symbol']:r for r in report['qualification']['indexes']}
        self.assertEqual(rows['NIFTY']['option_observations'],1)
        self.assertEqual(rows['BANKNIFTY']['option_observations'],0)
        self.assertEqual(rows['SENSEX']['option_observations'],0)
        self.assertEqual(report['counts']['malformed_events'],1)
        self.assertFalse(report['market_paper_qualified'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.e = OptionsEvidence(Path(self.temp.name)/'evidence.sqlite', enabled=True)
        self.e.initialize()

    def tearDown(self):
        self.temp.cleanup()

    def save(self, kind, payload, at=NOW):
        self.e.write(kind, json.dumps(payload), at.isoformat())

    def batch(self, at=NOW, missing=False):
        raw = None if missing else dict(last_price=100, oi=0, volume=0, last_trade_time=at.isoformat(),
            depth={'buy':[dict(price=99, quantity=65)],'sell':[dict(price=100, quantity=65)]})
        self.save('EXACT_QUOTES', dict(source_kind='SAMPLED_REST', provider='dhan',
            contract_metadata=[dict(security_id='104')], quotes=[project_quote(raw, '104', at)]), at)

    def test_counts_zero_vs_unknown_clock_and_observed_gaps(self):
        self.batch()
        self.batch(NOW+timedelta(seconds=120), missing=True)
        self.save('CHAIN_SNAPSHOT', dict(source_kind='BROKER_NORMALIZED', provider='dhan',
            chain={'source_at':None}, index_quote={'source_at':None}))
        self.save('GAP', {'count':2})
        r = build_report(self.e, NOW.date(), NOW+timedelta(seconds=130))
        self.assertEqual(r['counts']['quote_batches'], 2)
        self.assertEqual(r['counts']['unknown_oi'], 1)
        self.assertEqual(r['counts']['unknown_volume'], 1)
        self.assertEqual(r['counts']['missing_quotes'], 1)
        self.assertEqual(r['counts']['missing_trade_times'], 1)
        self.assertEqual(r['counts']['missing_chain_source_times'], 1)
        self.assertEqual(r['counts']['detected_failures'], 2)
        self.assertEqual(r['contracts'][0]['longest_observed_gap_seconds'], 120)
        self.assertFalse(r['market_paper_qualified'] or r['probability_available'])
        self.assertEqual(r['state'], 'DATA_ISSUES')

    def test_concurrent_chain_and_quote_writes_finalize_counters_after_commit(self):
        from concurrent.futures import ThreadPoolExecutor
        self.e.pending_drops = 3
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda i: self.save('TEST_WRITE', {'i':i}), range(30)))
        with self.e.connect() as db:
            count = db.execute('SELECT count(*) FROM events').fetchone()[0]
            gaps = db.execute("SELECT payload FROM events WHERE kind='GAP'").fetchall()
            last = db.execute('SELECT known_at FROM events ORDER BY sequence DESC LIMIT 1').fetchone()[0]
        self.assertEqual(self.e.saved, count)
        self.assertEqual(self.e.last_saved, last)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(json.loads(gaps[0][0])['count'], 3)
        self.assertEqual(self.e.pending_drops, 0)

    def test_day_filter_uses_ist_not_utc_and_does_not_mix_dates(self):
        self.batch(NOW-timedelta(days=1))
        self.batch()
        r = build_report(self.e, NOW.date(), NOW+timedelta(seconds=1))
        self.assertEqual(r['counts']['quote_batches'], 1)
        self.assertEqual(r['state'], 'COLLECTING_UNQUALIFIED')
        self.assertEqual(r['minutes_with_quote_samples'], 1)

    def test_bounded_audit_explicitly_partial(self):
        self.batch()
        self.batch(NOW+timedelta(seconds=15))
        r = build_report(self.e, NOW.date(), NOW+timedelta(seconds=30), max_events=1)
        self.assertTrue(r['partial'])
        self.assertEqual(r['state'], 'PARTIAL_AUDIT')
        r = build_report(self.e, NOW.date(), NOW+timedelta(seconds=30), max_bytes=1)
        self.assertTrue(r['partial'])
        self.assertEqual(r['counts']['quote_batches'], 0)

    def test_empty_closed_day_and_disabled_no_database_creation(self):
        off = OptionsEvidence(Path(self.temp.name)/'absent.sqlite')
        r = build_report(off, (NOW-timedelta(days=2)).date(), NOW)
        self.assertEqual(r['state'], 'AWAITING_REGULAR_SESSION')
        self.assertIsNone(r['elapsed_regular_minutes'])
        self.assertFalse(off.path.exists())
        self.assertEqual(r['storage']['bytes'], 0)

    def test_bad_source_and_future_event_cannot_be_quality_evidence(self):
        self.save('EXACT_QUOTES', {'source_kind':'SYNTHETIC_TEST','provider':'mock'})
        self.batch(NOW+timedelta(seconds=15))
        r = build_report(self.e, NOW.date(), NOW)
        self.assertEqual(r['counts']['quote_batches'], 0)
        self.assertEqual(r['counts']['malformed_events'], 2)
        self.assertEqual(r['state'], 'DATA_ISSUES')

    def test_trade_clock_audited_independently_of_recorded_issue_flags(self):
        q = project_quote(dict(oi=0, volume=0), '104', NOW)
        q['issues'] = []
        q['last_trade_at'] = (NOW+timedelta(seconds=1)).isoformat()
        self.save('EXACT_QUOTES', dict(source_kind='SAMPLED_REST', provider='dhan',
            contract_metadata=[dict(security_id='104')], quotes=[q]))
        r = build_report(self.e, NOW.date(), NOW)
        self.assertEqual(r['counts']['stale_or_future_trades'], 1)

    def test_chain_source_time_checks_missing_stale_future_and_boundaries(self):
        for i, source in enumerate((None, NOW-timedelta(seconds=16), NOW+timedelta(seconds=1),
                                    NOW-timedelta(seconds=15), NOW)):
            self.save('CHAIN_SNAPSHOT', dict(source_kind='BROKER_NORMALIZED', provider='dhan',
                chain={'source_at': source.isoformat() if source else None, 'case': i},
                index_quote={'source_at': NOW.isoformat()}))
        report = build_report(self.e, NOW.date(), NOW)
        self.assertEqual(report['counts']['chain_snapshots'], 5)
        self.assertEqual(report['counts']['missing_chain_source_times'], 1)
        self.assertEqual(report['counts']['stale_or_future_chain_source_times'], 2)
        self.assertEqual(report['state'], 'DATA_ISSUES')

    def test_missing_chain_source_clock_alone_marks_data_issues(self):
        self.save('CHAIN_SNAPSHOT', dict(source_kind='BROKER_NORMALIZED', provider='dhan',
            chain={'source_at': None}, index_quote={'source_at': NOW.isoformat()}))
        report = build_report(self.e, NOW.date(), NOW)
        self.assertEqual(report['counts']['missing_chain_source_times'], 1)
        self.assertEqual(report['counts']['stale_or_missing_index_times'], 0)
        self.assertEqual(report['state'], 'DATA_ISSUES')
        self.assertFalse(report['market_paper_qualified'])

    def test_book_quality_rechecked_when_recorded_flags_are_missing(self):
        cases = [
            ({'buy':[{'price':101}], 'sell':[{'price':100}]}, 1, 0),
            ({'buy':[{'price':99},{'price':100}], 'sell':[{'price':101}]}, 1, 0),
            ({'buy':[{'price':None}], 'sell':[{'price':101}]}, 0, 1),
            ({'buy':[{'price':99}], 'sell':[{'price':101}]}, 0, 0),
        ]
        for i, (depth, invalid, missing) in enumerate(cases):
            at = NOW + timedelta(seconds=i)
            quote = project_quote(dict(last_trade_time=at.isoformat()), str(104+i), at)
            quote['displayed_depth'], quote['issues'] = depth, []
            self.save('EXACT_QUOTES', dict(source_kind='SAMPLED_REST', provider='dhan',
                contract_metadata=[dict(security_id=str(104+i))], quotes=[quote]), at)
        report = build_report(self.e, NOW.date(), NOW+timedelta(seconds=4))
        self.assertEqual(report['counts']['invalid_displayed_books'], 2)
        self.assertEqual(report['counts']['missing_two_sided_books'], 1)
        self.assertEqual(report['state'], 'DATA_ISSUES')
        self.assertFalse(report['market_paper_qualified'])

    def test_malformed_batch_does_not_count_partial_evidence(self):
        good = project_quote(dict(oi=0, volume=0), '104', NOW)
        bad = project_quote(dict(oi=0, volume=0), '105', NOW)
        bad['issues'] = [None]
        self.save('EXACT_QUOTES', dict(source_kind='SAMPLED_REST', provider='dhan',
            contract_metadata=[dict(security_id='104'), dict(security_id='105')], quotes=[good, bad]))
        self.save('CHAIN_SNAPSHOT', dict(source_kind='BROKER_NORMALIZED', provider='dhan',
            chain='invalid', index_quote={}))
        report = build_report(self.e, NOW.date(), NOW)
        self.assertEqual(report['counts']['malformed_events'], 2)
        self.assertEqual(report['counts']['quote_batches'], 0)
        self.assertEqual(report['counts']['quote_observations'], 0)
        self.assertEqual(report['counts']['chain_snapshots'], 0)
        self.assertEqual(report['contracts'], [])
        self.assertEqual(report['state'], 'DATA_ISSUES')

    def test_quality_api_date_bounds_read_only_and_no_store(self):
        app = FastAPI()
        app.include_router(router)
        app.state.options_evidence = self.e
        self.batch()
        before = self.e.path.read_bytes()
        with patch('app.services.market_data.utcnow', return_value=NOW), TestClient(app) as client:
            result = client.get('/api/v1/options-lab/quality')
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.headers['cache-control'], 'no-store')
            self.assertEqual(result.json()['counts']['quote_batches'], 1)
            self.assertEqual(client.get('/api/v1/options-lab/quality?day=2026-11-10').status_code, 422)
            self.assertEqual(client.get('/api/v1/options-lab/quality?day=2020-01-01').status_code, 422)
        self.assertEqual(before, self.e.path.read_bytes())

    def test_pilot_expiry_and_closed_session_never_offer_quote_requests(self):
        self.e.pilot_until = (NOW-timedelta(days=1)).date()
        self.e.task = object()
        sampler = ExactQuoteSampler(self.e, metadata(), object(), enabled=True)
        self.assertFalse(sampler.offer(inputs(), NOW))
        self.assertFalse(self.e.observe(inputs(), 'dhan', NOW))
        self.e.pilot_until = NOW.date()
        self.assertTrue(self.e.pilot_active(NOW))
        self.assertFalse(self.e.observe(inputs(), 'dhan', NOW-timedelta(days=2)))
        self.assertFalse(self.e.pilot_active(NOW+timedelta(days=1)))
        with patch.object(self.e, 'storage_status', return_value={'state':'NEAR_QUOTA'}):
            self.assertFalse(sampler.offer(inputs(), NOW))
            self.assertFalse(self.e.observe(inputs(), 'dhan', NOW))
            self.assertIn('storage', self.e.error)

    def test_outside_window_source_failures_do_not_contaminate_pilot_gaps(self):
        self.e.failure(NOW-timedelta(days=2))
        self.assertEqual(self.e.pending_drops, 0)
        self.assertIsNone(self.e.error)
        self.e.failure(NOW)
        self.assertEqual(self.e.pending_drops, 1)
        self.e.pilot_until = (NOW-timedelta(days=1)).date()
        self.e.failure(NOW)
        self.assertEqual(self.e.pending_drops, 1)
