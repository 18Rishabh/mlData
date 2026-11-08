from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sqlite3

from app.services.market_data import IST
from app.services.options_ledger import OptionsLedger, RevisionConflict
from app.services.options_simulation import DEFAULTS

AT = datetime(2026, 11, 9, 10, 0, tzinfo=IST)
CONTRACT = dict(source='SYNTHETIC', symbol='SYNTH-NIFTY', security_id='SYN-CE-1',
                side='CE', expiry='2026-11-12', lot_size=25, tick_size=.05)


def book(at, bid=119, ask=120, quantity=500):
    return dict(security_id='SYN-CE-1', bid=bid, ask=ask, bid_quantity=quantity,
                ask_quantity=500, book_source_at=at.isoformat(), received_at=at.isoformat())


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'synthetic.db'
        self.ledger = OptionsLedger(self.path)
        self.ledger.initialize()
        self.ledger.create('demo', DEFAULTS, AT)

    def reserve(self):
        return self.ledger.apply('demo', 'reserve', 0, 'RESERVE', AT,
                                 contract=CONTRACT, quote=book(AT), stop=102, target=156)

    def open(self):
        self.reserve()
        at = AT+timedelta(seconds=3)
        return self.ledger.apply('demo', 'open', 1, 'OBSERVE', at, quote=book(at))

    def test_restart_preserves_reserved_fill_hold_and_costed_exit(self):
        reserved = self.reserve()
        self.assertTrue(reserved['summary']['pending_entry'])
        self.ledger = OptionsLedger(self.path)
        self.assertEqual(self.ledger.read('demo'), reserved)
        at = AT+timedelta(seconds=3)
        opened = self.ledger.apply('demo', 'open', 1, 'OBSERVE', at, quote=book(at))
        self.assertEqual(opened['summary']['action'], 'HOLD')
        self.assertFalse(opened['summary']['market_qualified'])
        at += timedelta(seconds=3)
        closed = self.ledger.apply('demo', 'target', 2, 'OBSERVE', at, quote=book(at, 160, 161))
        self.assertFalse(closed['summary']['position_open'])
        self.assertEqual(closed['state']['closed'][0]['reason'], 'TARGET')
        self.assertAlmostEqual(closed['summary']['cash'], DEFAULTS['capital']+closed['summary']['realized_pnl'], 2)
        self.assertEqual(OptionsLedger(self.path).read('demo'), closed)

    def test_duplicate_is_exactly_once_and_changed_payload_rejected(self):
        reserved = self.reserve()
        self.assertEqual(self.reserve(), reserved)
        self.assertEqual(self.ledger.read('demo')['revision'], 1)
        with self.assertRaises(RevisionConflict):
            self.ledger.apply('demo', 'reserve', 0, 'RESERVE', AT,
                              contract=CONTRACT, quote=book(AT), stop=100, target=156)

    def test_revision_race_has_only_one_winner(self):
        def submit(request):
            try:
                self.ledger.apply('demo', request, 0, 'GAP', AT)
                return 'committed'
            except RevisionConflict:
                return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(submit, ['one', 'two'])), ['committed', 'conflict'])
        self.assertEqual(self.ledger.read('demo')['revision'], 1)

    def test_gap_and_missing_bid_never_invent_exit_fill(self):
        self.open()
        at = AT+timedelta(seconds=8)
        gap = self.ledger.apply('demo', 'gap', 2, 'GAP', at)
        self.assertEqual(gap['summary']['action'], 'EXIT_PENDING')
        self.assertIsNone(gap['summary']['mark'])
        at += timedelta(seconds=3)
        unavailable = book(at);unavailable['bid'] = None
        blocked = self.ledger.apply('demo', 'missing', 3, 'OBSERVE', at, quote=unavailable)
        self.assertTrue(blocked['summary']['position_open'])
        self.assertEqual(blocked['state']['closed'], [])
        at += timedelta(seconds=3)
        recovered = self.ledger.apply('demo', 'recover', 4, 'OBSERVE', at, quote=book(at))
        self.assertEqual(recovered['state']['closed'][0]['reason'], 'MONITORING_GAP')

    def test_insufficient_exit_capacity_and_stop_gap_loss_persist(self):
        opened = self.open()
        at = AT+timedelta(seconds=6)
        pending = self.ledger.apply('demo', 'thin', 2, 'OBSERVE', at, quote=book(at, 80, 81, 1))
        self.assertEqual(pending['summary']['action'], 'EXIT_PENDING')
        at += timedelta(seconds=3)
        closed = self.ledger.apply('demo', 'stop', 3, 'OBSERVE', at, quote=book(at, 70, 71))
        self.assertLess(closed['summary']['realized_pnl'], -DEFAULTS['per_trade_risk'])
        self.assertLess(closed['summary']['remaining_loss_budget'], DEFAULTS['daily_loss_limit'])
        self.assertLess(closed['summary']['cash'], opened['summary']['cash']+opened['state']['position']['debit'])

    def test_bad_time_or_command_rolls_back_without_revision(self):
        for kind, at in [('OTHER', AT), ('GAP', AT.replace(tzinfo=None)), ('GAP', AT-timedelta(days=1))]:
            with self.assertRaises(ValueError):
                self.ledger.apply('demo', 'bad', 0, kind, at)
        self.assertEqual(self.ledger.read('demo')['revision'], 0)
        self.reserve()
        with self.assertRaises(ValueError):
            self.ledger.apply('demo', 'same-time', 1, 'OBSERVE', AT, quote=book(AT))
        self.assertEqual(self.ledger.read('demo')['revision'], 1)

    def test_market_contract_and_implicit_risk_rejected(self):
        for contract, stop in [({**CONTRACT,'source':'dhan'}, 102), (CONTRACT, None), (CONTRACT, True)]:
            with self.assertRaises(ValueError):
                self.ledger.apply('demo', 'bad', 0, 'RESERVE', AT, contract=contract,
                                  quote=book(AT), stop=stop, target=156)
        self.assertEqual(self.ledger.read('demo')['revision'], 0)

    def test_daily_budget_is_not_silently_reset_and_read_does_not_create(self):
        tomorrow = AT+timedelta(days=1)
        with self.assertRaises(ValueError):
            self.ledger.apply('demo', 'next-day', 0, 'RESERVE', tomorrow,
                              contract=CONTRACT, quote=book(tomorrow), stop=102, target=156)
        missing = Path(self.tmp.name)/'missing.db'
        with self.assertRaises(sqlite3.OperationalError):
            OptionsLedger(missing).read('demo')
        self.assertFalse(missing.exists())

    def test_transition_failure_is_atomic_and_retryable(self):
        with patch('app.services.options_ledger.step', side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError):
                self.ledger.apply('demo', 'retry', 0, 'GAP', AT)
        self.assertEqual(self.ledger.read('demo')['revision'], 0)
        result = self.ledger.apply('demo', 'retry', 0, 'GAP', AT)
        self.assertEqual(result['revision'], 1)
        self.assertEqual(result['summary']['scope'], 'RECORDED_OBSERVATION')

    def test_capacity_preserves_reads_and_idempotent_retry(self):
        result = self.reserve()
        with patch('app.services.options_ledger.MAX_COMMANDS', 1):
            self.assertEqual(self.reserve(), result)
            with self.assertRaises(ValueError):
                self.ledger.apply('demo', 'full', 1, 'GAP', AT+timedelta(seconds=1))
        self.assertEqual(self.ledger.read('demo'), result)

    def test_silent_monitoring_gap_cannot_fill_at_first_returned_quote(self):
        self.open()
        at = AT+timedelta(minutes=2)
        result = OptionsLedger(self.path).apply('demo', 'late', 2, 'OBSERVE', at, quote=book(at, 160, 161))
        self.assertTrue(result['summary']['position_open'])
        self.assertEqual(result['summary']['action'], 'EXIT_PENDING')
        self.assertIsNone(result['summary']['mark'])
        self.assertEqual(result['state']['closed'], [])
