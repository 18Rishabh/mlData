import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from journal import Intent, Journal


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'paper.sqlite3'
        self.intent = Intent('synthetic-event', 'fixture-v1', 'synthetic-contract',
                             'NIFTY', '2026-09-29', 'CE', 'BUY', 10, 10, '100.00')

    def test_restart_and_canonical_retry(self):
        self.assertTrue(Journal(self.path).record(self.intent)['created'])
        result = Journal(self.path).record(replace(self.intent, limit_price='100'))
        self.assertFalse(result['created'])
        self.assertEqual(result['status'], 'RECORDED_ONLY')

    def test_conflicting_event_rejected(self):
        journal = Journal(self.path)
        journal.record(self.intent)
        with self.assertRaises(ValueError):
            journal.record(replace(self.intent, quantity=20))

    def test_concurrent_retries_record_once(self):
        journal = Journal(self.path)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: journal.record(self.intent), range(12)))
        self.assertEqual(sum(r['created'] for r in results), 1)

    def test_invalid_inputs(self):
        journal = Journal(self.path)
        for changes in ({'quantity': 11}, {'quantity': True}, {'lot_size': 0},
                        {'limit_price': 'NaN'}, {'limit_price': '-1'},
                        {'expiry': 'not-a-date'}, {'event_id': ''}, {'option_side': 'CALL'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                journal.record(replace(self.intent, **changes))
