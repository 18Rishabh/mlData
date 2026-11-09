from copy import deepcopy
from datetime import datetime, timedelta
import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes import router
from app.services.equity_audit import audit_dataset, calendar_day
from app.services.equity_backtest import backtest
from app.services.market_data import IST, timestamp
from tests.equity_study_fixture import dataset, config, NOW


class DatasetAuditTests(unittest.TestCase):
    def test_scheduled_holiday_is_distinct_from_missing_feed_and_split_unchanged(self):
        data = dataset()
        data['sessions'] = ['2026-10-20'] + data['sessions']
        data['intraday'] = [b for b in data['intraday'] if timestamp(b['time']).astimezone(IST).date().isoformat() != '2026-11-04']
        audit = audit_dataset(data, NOW)
        self.assertEqual(audit['sessions'][0]['coverage'], 'SCHEDULED_HOLIDAY_NO_BARS')
        self.assertEqual(audit['sessions'][0]['holiday'], 'Dussehra')
        self.assertEqual(audit['sessions'][-1]['coverage'], 'MISSING_ALL_BARS')
        self.assertEqual(audit['sessions'][-1]['calendar_status'], 'SCHEDULED_REGULAR')
        report = backtest(data, config(), NOW)
        self.assertEqual(report['split']['holdout'], data['sessions'][-3:])
        self.assertEqual([r['date'] for r in report['sessions']], data['sessions'])
        self.assertIsNone(report['all']['net_pnl'])
        self.assertEqual(report['data_audit'], audit)

    def test_prefix_tail_and_single_missing_slot_detected(self):
        data = dataset()
        audit = audit_dataset(data, NOW)
        self.assertEqual(audit['sessions'][0]['observed_prefix_bars'], 72)
        self.assertEqual(audit['sessions'][0]['outside_prefix_bars'], 3)
        removed = data['intraday'].pop(1)
        row = audit_dataset(data, NOW)['sessions'][0]
        self.assertEqual(row['coverage'], 'PARTIAL_PREFIX')
        self.assertEqual(row['missing_prefix_bars'], 1)
        self.assertEqual(timestamp(row['first_missing_at']), timestamp(removed['time']))

    def test_uploaded_verification_claims_never_upgrade_evidence(self):
        data = dataset()
        data['source'].update(calendar='VERIFIED', adjustments='VERIFIED', identity_history='VERIFIED')
        data['audit'] = {'live_execution_qualified': True}
        data['identity']['verified'] = True
        audit = audit_dataset(data, NOW)
        self.assertFalse(audit['source_claims_trusted'])
        self.assertFalse(audit['live_execution_qualified'])
        self.assertEqual(audit['identity']['status'], 'HISTORICAL_CONTINUITY_UNVERIFIED')
        self.assertEqual(audit['adjustments']['status'], 'UNVERIFIED')
        self.assertIsNone(audit['calendar']['amendments_reviewed_through'])

    def test_bars_on_annual_holiday_are_a_conflict_not_verified_session(self):
        data = dataset()
        old = data['sessions'][0]
        data['sessions'][0] = '2026-10-20'
        for bar in data['intraday']:
            if bar['time'].startswith(old):
                bar['time'] = bar['time'].replace(old, '2026-10-20')
        row = audit_dataset(data, NOW)['sessions'][0]
        self.assertEqual(row['coverage'], 'HOLIDAY_DATA_CONFLICT')

    def test_omitted_internal_weekday_is_visible_without_changing_dataset(self):
        data = dataset()
        missing = data['sessions'].pop(2)
        data['intraday'] = [b for b in data['intraday'] if not b['time'].startswith(missing)]
        before = deepcopy(data)
        audit = audit_dataset(data, NOW)
        self.assertIn(missing, [r['date'] for r in audit['omitted_dates']])
        self.assertEqual(data, before)
        self.assertEqual(len(audit['sessions']), len(data['sessions']))

    def test_other_year_and_special_session_are_never_assumed_regular(self):
        self.assertEqual(calendar_day(datetime(2027, 1, 4).date())[0], 'UNVERIFIED_YEAR')
        self.assertEqual(calendar_day(datetime(2026, 11, 8).date())[0], 'SPECIAL_SESSION_UNSUPPORTED')
        data = dataset()
        for key in ('daily', 'intraday'):
            for bar in data[key]:
                bar['time'] = (timestamp(bar['time'])-timedelta(days=364)).isoformat()
        data['sessions'] = [(datetime.fromisoformat(d)-timedelta(days=364)).date().isoformat() for d in data['sessions']]
        audit = audit_dataset(data, NOW)
        self.assertEqual(audit['summary']['unverified_calendar_dates'], len(data['sessions']))

    def test_audit_fingerprint_repeatable_but_data_change_visible(self):
        data = dataset()
        a, b = audit_dataset(data, NOW), audit_dataset(data, NOW+timedelta(hours=1))
        self.assertEqual(a['spec_sha256'], b['spec_sha256'])
        self.assertEqual(a['data_sha256'], b['data_sha256'])
        data['intraday'].pop(1)
        changed = audit_dataset(data, NOW)
        self.assertNotEqual(a['data_sha256'], changed['data_sha256'])
        self.assertEqual(a['spec_sha256'], changed['spec_sha256'])

    def test_api_same_origin_bounds_busy_and_invalid_data(self):
        app = FastAPI(); app.include_router(router)
        headers = {'Origin': 'http://testserver', 'X-Desk-Paper': '1'}
        with TestClient(app) as client:
            path = '/api/v1/equities/audit'
            self.assertEqual(client.post(path, json={'dataset':dataset()}).status_code, 403)
            self.assertEqual(client.post(path, headers=headers, json={'dataset':dataset()}).status_code, 200)
            self.assertEqual(client.post(path, headers=headers, json={'dataset':{}}).status_code, 422)
            self.assertFalse(app.state.equity_study_busy)
            app.state.equity_study_busy = True
            self.assertEqual(client.post(path, headers=headers, json={'dataset':dataset()}).status_code, 409)
            app.state.equity_study_busy = False
            self.assertEqual(client.post(path, headers=headers, content=b' '*(4*1024*1024+1)).status_code, 413)
            self.assertFalse(app.state.equity_study_busy)
