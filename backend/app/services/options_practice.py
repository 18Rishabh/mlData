"""Manual, fabricated practice steps. No feed, scheduling, orders or messaging."""
from datetime import datetime, timedelta
import sqlite3

from app.services.market_data import IST
from app.services.options_ledger import OptionsLedger, RevisionConflict, MAX_COMMANDS
from app.services.options_replay import verify_export
from app.services.options_simulation import validate

START = datetime(2026, 11, 9, 10, 0, tzinfo=IST)
ACCOUNT = 'practice'


class OptionsPractice:
    def __init__(self, path):
        self.ledger = OptionsLedger(path)

    def status(self):
        result = dict(classification='SYNTHETIC_TEST', live_order_execution=False,
                      market_qualified=False, command_limit=MAX_COMMANDS, account=None)
        if self.ledger.path.exists():
            try:
                result['account'] = self.ledger.read(ACCOUNT)
            except KeyError:
                pass
        return result

    def create(self, config):
        config = validate(config)
        self.ledger.initialize()
        try:
            self.ledger.create(ACCOUNT, config, START)
        except sqlite3.IntegrityError:
            if self.ledger.read(ACCOUNT)['state']['config'] != config:
                raise RevisionConflict('An account already exists with different assumptions. Load it instead.') from None
        return self.status()

    def command(self, request_id, revision, action, symbol, side, stop, target):
        if symbol not in ('NIFTY', 'BANKNIFTY', 'SENSEX') or side not in ('CE', 'PE'):
            raise ValueError('Choose an index and CE or PE.')
        if action not in ('reserve', 'next', 'target', 'stop', 'missing', 'gap'):
            raise ValueError('Choose a practice step.')
        if type(revision) is not int or not 0 <= revision < MAX_COMMANDS:
            raise ValueError('Practice revision is invalid or the session is full.')
        if not self.ledger.path.exists():
            raise ValueError('Create a synthetic account first.')
        # Deterministic virtual clock makes retries identical, independent of wall time.
        at = START+timedelta(seconds=3*revision)
        contract = dict(source='SYNTHETIC', symbol='SYNTH-'+symbol,
                        security_id='SYN-'+symbol+'-'+side, side=side,
                        expiry='2026-11-12', lot_size=25, tick_size=.05)
        bid, ask = (160, 161) if action == 'target' else (80, 81) if action == 'stop' else (119, 120)
        quote = dict(security_id=contract['security_id'], bid=None if action == 'missing' else bid,
                     ask=ask, bid_quantity=500, ask_quantity=500,
                     book_source_at=at.isoformat(), received_at=at.isoformat())
        self.ledger.apply(ACCOUNT, request_id, revision,
                          'RESERVE' if action == 'reserve' else 'GAP' if action == 'gap' else 'OBSERVE',
                          at, quote=quote, contract=contract if action == 'reserve' else None,
                          stop=stop if action == 'reserve' else None, target=target if action == 'reserve' else None)
        return self.status()

    def export(self):
        report = self.ledger.export(ACCOUNT)
        return {'report': report, 'verification': verify_export(report)}
