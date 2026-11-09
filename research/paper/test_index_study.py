import copy
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from index_study import study, import_dhan_chart


def fixture(symbol='NIFTY', down=False):
    opening = datetime.fromisoformat('2026-11-04T09:15:00+05:30')
    bars = []
    for i in range(60):
        close = 100 if i < 15 else (98 if down else 102) if i == 15 else (97 if down else 103)
        bars.append({'start_at': (opening+timedelta(minutes=i)).isoformat(),
                     'open': close, 'high': close+1, 'low': close-1, 'close': close})
    return {'schema': 'index-study-input-v1', 'symbol': symbol,
            'exchange': 'BSE' if symbol == 'SENSEX' else 'NSE', 'data_kind': 'SYNTHETIC',
            'as_of': '2026-11-04T10:15:00+05:30',
            'source': {'name': 'Fabricated unit-test candles', 'retrieved_at': '2026-11-04T10:15:00+05:30',
                       'availability_assumption': 'BAR_END_ASSUMED'},
            'sessions': [{'date': '2026-11-04', 'open_at': opening.isoformat(),
                          'close_at': '2026-11-04T10:15:00+05:30'}], 'bars': bars}


class IndexStudyTests(unittest.TestCase):
    def test_all_indices_and_signed_excursions(self):
        for symbol in ('NIFTY', 'BANKNIFTY', 'SENSEX'):
            for down in (False, True):
                row = study(fixture(symbol, down))['sessions'][0]
                self.assertEqual(row['direction'], 'DOWN' if down else 'UP')
                self.assertEqual(row['signal_at'], '2026-11-04T09:32:00+05:30')
                self.assertEqual(row['horizons']['5'], {'status': 'measured', 'directional_points': 0,
                                                       'favourable_points': 1, 'adverse_points': 1})

    def test_forming_bar_cannot_confirm_and_later_data_cannot_change_signal(self):
        doc = fixture()
        doc['as_of'] = '2026-11-04T09:31:30+05:30'
        report = study(doc)
        self.assertEqual(report['sessions'][0]['status'], 'pending')
        self.assertEqual(report['excluded_unclosed_bars'], 44)
        doc['as_of'] = '2026-11-04T09:32:00+05:30'
        doc['bars'][16]['high'] = 900
        report = study(doc)
        self.assertEqual(report['sessions'][0]['horizons']['5']['status'], 'pending')
        doc['as_of'] = '2026-11-04T10:15:00+05:30'
        row = study(doc)['sessions'][0]
        self.assertEqual(row['horizons']['5']['favourable_points'], 1)

    def test_gap_before_signal_does_not_create_later_signal(self):
        doc = fixture()
        del doc['bars'][15]
        row = study(doc)['sessions'][0]
        self.assertEqual(row['reason'], 'gap_before_signal')
        self.assertIsNone(row['signal_at'])

    def test_later_gap_keeps_signal_but_withholds_affected_horizons(self):
        doc = fixture()
        del doc['bars'][25]
        report = study(doc)
        row = report['sessions'][0]
        self.assertEqual(row['status'], 'signal')
        self.assertEqual(row['horizons']['5']['status'], 'measured')
        self.assertEqual(row['horizons']['15']['status'], 'missing_bars')
        self.assertIsNone(report['summary']['15']['median_directional_points'])
        self.assertEqual(report['summary']['5']['median_directional_points'], 0)

    def test_missing_opening_and_no_signal_are_distinct(self):
        doc = fixture()
        del doc['bars'][0]
        self.assertEqual(study(doc)['sessions'][0]['reason'], 'opening_range_missing_or_incomplete')
        doc = fixture()
        for bar in doc['bars']:
            bar.update(open=100, high=101, low=99, close=100)
        self.assertEqual(study(doc)['sessions'][0]['status'], 'no_signal')

    def test_equality_and_opposite_close_reset_confirmation(self):
        doc = fixture()
        for i, close in ((15, 101), (16, 102), (17, 98), (18, 102), (19, 103)):
            doc['bars'][i].update(open=close, high=close+1, low=close-1, close=close)
        self.assertEqual(study(doc)['sessions'][0]['signal_at'], '2026-11-04T09:35:00+05:30')

    def test_special_session_and_session_censoring(self):
        doc = fixture()
        # Short explicitly supplied window is honored without assuming a weekday calendar.
        doc['sessions'][0]['close_at'] = '2026-11-04T09:35:00+05:30'
        doc['bars'] = doc['bars'][:20]
        row = study(doc)['sessions'][0]
        self.assertEqual(row['horizons']['5']['status'], 'session_censored')
        self.assertIsNone(row['horizons']['5']['directional_points'])

    def test_invalid_values_metadata_order_and_calendar_rejected(self):
        changes = [lambda d: d.update(exchange='BSE'),
                   lambda d: d['bars'][0].update(close=None),
                   lambda d: d['bars'][0].update(close=True),
                   lambda d: d['bars'][0].update(close=float('nan')),
                   lambda d: d['bars'][0].update(low=110),
                   lambda d: d['bars'].append(copy.deepcopy(d['bars'][-1])),
                   lambda d: d.update(as_of='2026-11-04T10:15:00'),
                   lambda d: d['source'].update(retrieved_at='2026-11-04T09:16:00+05:30'),
                   lambda d: d['source'].pop('availability_assumption'),
                   lambda d: d['sessions'][0].update(date='2026-11-05')]
        for change in changes:
            with self.subTest(change=change):
                doc = fixture()
                change(doc)
                with self.assertRaises((ValueError, KeyError)):
                    study(doc)

    def test_no_input_mutation_or_unrequested_source_fields(self):
        doc = fixture()
        doc['source']['extra'] = 'not exported'
        before = copy.deepcopy(doc)
        result = study(doc)
        self.assertEqual(doc, before)
        self.assertNotIn('extra', result['source'])

    def test_saved_dhan_import_matches_normalized_study_and_preserves_gaps(self):
        doc = fixture()
        bars = doc.pop('bars')
        doc['source']['timestamp_kind'] = 'BAR_START_EPOCH_SECONDS'
        chart = {key: [bar[key] for bar in bars] for key in ('open', 'high', 'low', 'close')}
        chart['timestamp'] = [int(datetime.fromisoformat(bar['start_at']).timestamp()) for bar in bars]
        imported = import_dhan_chart(doc, {'status': 'success', 'data': chart})
        self.assertEqual(study(imported)['summary'], study(fixture())['summary'])
        for key in chart:
            del chart[key][25]
        self.assertEqual(study(import_dhan_chart(doc, chart))['sessions'][0]['horizons']['15']['status'], 'missing_bars')
        chart['close'].pop()
        with self.assertRaises(ValueError):
            import_dhan_chart(doc, chart)
        with self.assertRaises(ValueError):
            import_dhan_chart(doc, {'status': 'failure', 'data': chart})
        doc['source'].pop('timestamp_kind')
        with self.assertRaises(ValueError):
            import_dhan_chart(doc, chart)

    def test_cli_hashes_input_refuses_overwrite_and_sanitizes_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory)/'input.json', Path(directory)/'report.json'
            source.write_text(json.dumps(fixture()), encoding='utf-8')
            command = [sys.executable, '-B', str(Path(__file__).with_name('index_study.py')), str(source), '--output', str(target)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(target.read_text(encoding='utf-8'))
            self.assertEqual(len(report['input_sha256']), 64)
            original = target.read_bytes()
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)
            self.assertEqual(target.read_bytes(), original)
            source.write_text('{"sensitive_input":"private-test-value"}', encoding='utf-8')
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn('private-test-value', result.stdout+result.stderr)


if __name__ == '__main__':
    unittest.main()
