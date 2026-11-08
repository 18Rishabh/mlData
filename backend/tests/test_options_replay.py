from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
import contextlib
import io
from unittest.mock import patch

from app.services.options_ledger import OptionsLedger, encode
from app.services.options_replay import verify_export
from app.services.options_simulation import DEFAULTS
from app.services.options_ledger_cli import main
from test_options_ledger import AT, CONTRACT, book


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'original.sqlite3'
        self.ledger = OptionsLedger(self.path)
        self.ledger.initialize(); self.ledger.create('demo', DEFAULTS, AT)

    def complete(self):
        self.ledger.apply('demo', 'reserve', 0, 'RESERVE', AT, contract=CONTRACT,
                          quote=book(AT), stop=102, target=156)
        at = AT+timedelta(seconds=3)
        self.ledger.apply('demo', 'fill', 1, 'OBSERVE', at, quote=book(at))
        at += timedelta(seconds=3)
        self.ledger.apply('demo', 'exit', 2, 'OBSERVE', at, quote=book(at, 160, 161))
        return self.ledger.export('demo')

    def test_complete_replay_preserves_source_and_matches_cash_costs(self):
        report = self.complete(); before = self.path.read_bytes()
        result = verify_export(report)
        self.assertTrue(result['verified'])
        self.assertEqual(result['commands_verified'], 3)
        self.assertEqual(result['summary'], self.ledger.read('demo')['summary'])
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(report, self.ledger.export('demo'))

    def test_empty_account_replays(self):
        self.assertEqual(verify_export(self.ledger.export('demo'))['commands_verified'], 0)

    def test_removed_reordered_duplicate_and_changed_commands_fail(self):
        report = self.complete()
        variants = []
        missing = deepcopy(report); missing['commands'].pop(1); variants.append(missing)
        reordered = deepcopy(report); reordered['commands'].reverse(); variants.append(reordered)
        duplicate = deepcopy(report); duplicate['commands'][1]['request'] = 'reserve'; variants.append(duplicate)
        changed = deepcopy(report); changed['commands'][0]['payload']['stop'] = 101; variants.append(changed)
        extra = deepcopy(report); extra['market_qualified'] = True; variants.append(extra)
        for candidate in variants:
            with self.subTest(candidate=candidate['commands'][0]['request']), self.assertRaises(ValueError):
                verify_export(candidate)

    def test_rehashed_input_still_must_reproduce_intermediate_result(self):
        report = self.complete()
        command = report['commands'][0]; command['payload']['target'] = 150
        command['fingerprint'] = sha256(encode(command['payload']).encode()).hexdigest()
        with self.assertRaises(ValueError):
            verify_export(report)

    def test_altered_cash_config_version_or_final_hash_fails(self):
        report = self.complete()
        variants = []
        for key in ('engine_version', 'ledger_version', 'classification', 'final_sha256'):
            altered = deepcopy(report); altered[key] = 'other'; variants.append(altered)
        altered = deepcopy(report); altered['final']['state']['cash'] += 100; variants.append(altered)
        altered = deepcopy(report); altered['config']['flat_fee_per_order'] += 1; variants.append(altered)
        for candidate in variants:
            with self.assertRaises(ValueError): verify_export(candidate)

    def test_gap_replay_preserves_unresolved_position(self):
        self.ledger.apply('demo', 'reserve', 0, 'RESERVE', AT, contract=CONTRACT,
                          quote=book(AT), stop=102, target=156)
        at = AT+timedelta(seconds=3)
        self.ledger.apply('demo', 'fill', 1, 'OBSERVE', at, quote=book(at))
        at += timedelta(minutes=2)
        self.ledger.apply('demo', 'late', 2, 'OBSERVE', at, quote=book(at))
        result = verify_export(self.ledger.export('demo'))
        self.assertEqual(result['summary']['action'], 'EXIT_PENDING')
        self.assertIsNone(result['summary']['mark'])

    def test_bounds_and_malformed_reports_reject(self):
        for report in (None, [], {}, {'value':float('nan')}):
            with self.assertRaises(ValueError): verify_export(report)
        with patch('app.services.options_replay.MAX_EXPORT_BYTES', 1):
            with self.assertRaises(ValueError): verify_export(self.ledger.export('demo'))

    def test_cli_verifies_export_and_refuses_overwrite_without_source_mutation(self):
        self.complete()
        before = self.path.read_bytes()
        output = Path(self.tmp.name)/'export.json'
        args = ['export', '--database', str(self.path), '--account', 'demo', '--output', str(output)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(args), 0)
            content = output.read_bytes()
            self.assertEqual(main(['verify', str(output)]), 0)
            self.assertEqual(main(args), 1)
        self.assertEqual(output.read_bytes(), content)
        self.assertEqual(self.path.read_bytes(), before)

    def test_cli_duplicate_json_keys_and_missing_database_rejected(self):
        duplicate = Path(self.tmp.name)/'duplicate.json'
        duplicate.write_text('{"schema":"one","schema":"two"}')
        missing = Path(self.tmp.name)/'absent.db'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['verify', str(duplicate)]), 1)
            self.assertEqual(main(['export', '--database', str(missing), '--account', 'demo',
                                   '--output', str(Path(self.tmp.name)/'out.json')]), 1)
        self.assertFalse(missing.exists())
