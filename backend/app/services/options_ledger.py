"""Opt-in durable synthetic account. No API route, market adapter or broker dependency.

One account shares cash, loss budget and one-position limit across its contracts.
Commands and snapshots commit atomically. Loading never starts or advances a run.
"""
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sqlite3

from app.services.market_data import IST
from app.services.options_simulation import new_account, request_entry, step

VERSION = 'synthetic-options-ledger-v1'
MAX_COMMANDS = 256
MAX_OBSERVATION_GAP_SECONDS = 15


class RevisionConflict(ValueError):
    pass


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def identity(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', value):
        raise ValueError('A bounded plain identifier is required.')
    return value


def clock(at):
    if not isinstance(at, datetime) or at.utcoffset() is None:
        raise ValueError('An explicit timezone-aware observation time is required.')
    return at.astimezone(IST)


def view(state):
    position = state['position']
    action = ('EXIT_PENDING' if position and position['exit_reason'] else
              'HOLD' if position and position['mark'] is not None and not state['data_block'] else 'WAIT')
    return {'classification': 'SYNTHETIC_TEST', 'scope': 'RECORDED_OBSERVATION',
            'as_of': state['last_at'], 'action': action,
            'position_open': position is not None, 'pending_entry': state['pending'] is not None,
            'cash': state['cash'], 'realized_pnl': state['realized_pnl'],
            'remaining_loss_budget': max(0, state['config']['daily_loss_limit']-state['losses_consumed']),
            'mark': position['mark'] if position else None,
            'live_order_execution': False, 'market_qualified': False}


class OptionsLedger:
    def __init__(self, path):
        self.path = Path(path)

    def connect(self, readonly=False):
        return sqlite3.connect(self.path.resolve().as_uri()+('?mode=ro' if readonly else '?mode=rw'),
                               uri=True, timeout=5)

    def initialize(self):
        """Only an explicit caller creates the database; no startup integration."""
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS synthetic_option_accounts '
                       '(id TEXT PRIMARY KEY, session_day TEXT NOT NULL, revision INTEGER NOT NULL, state TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS synthetic_option_commands '
                       '(account TEXT NOT NULL, request TEXT NOT NULL, fingerprint TEXT NOT NULL, '
                       'revision INTEGER NOT NULL, payload TEXT NOT NULL, result TEXT NOT NULL, '
                       'PRIMARY KEY(account,request), UNIQUE(account,revision))')

    def create(self, account, config, at):
        identity(account); at = clock(at)
        state = new_account(config)
        with closing(self.connect()) as db, db:
            db.execute('INSERT INTO synthetic_option_accounts VALUES(?,?,?,?)',
                       (account, at.date().isoformat(), 0, encode(state)))
        return self.read(account)

    def read(self, account):
        identity(account)
        # mode=ro prevents a typo from creating an empty database.
        with closing(self.connect(readonly=True)) as db:
            row = db.execute('SELECT revision,state FROM synthetic_option_accounts WHERE id=?', (account,)).fetchone()
        if row is None:
            raise KeyError('Synthetic account not found.')
        state = json.loads(row[1])
        return {'schema': VERSION, 'revision': row[0], 'state': state, 'summary': view(state)}

    def export(self, account):
        """Read one consistent account/journal snapshot; never advances a run."""
        identity(account)
        with closing(self.connect(readonly=True)) as db:
            db.execute('BEGIN')
            row = db.execute('SELECT session_day,revision,state FROM synthetic_option_accounts WHERE id=?', (account,)).fetchone()
            if row is None:
                raise KeyError('Synthetic account not found.')
            commands = db.execute('SELECT request,fingerprint,revision,payload,result FROM synthetic_option_commands '
                                  'WHERE account=? ORDER BY revision', (account,)).fetchall()
        state = json.loads(row[2])
        final = dict(schema=VERSION, revision=row[1], state=state, summary=view(state))
        return dict(schema='synthetic-options-export-v1', engine_version=state['version'],
                    ledger_version=VERSION, classification='SYNTHETIC_TEST', account=account,
                    session_day=row[0], config=state['config'], revision=row[1],
                    commands=[dict(request=r[0], fingerprint=r[1], revision=r[2],
                                   payload=json.loads(r[3]), result_sha256=sha256(r[4].encode()).hexdigest())
                              for r in commands], final=final,
                    final_sha256=sha256(encode(final).encode()).hexdigest())

    def apply(self, account, request, expected_revision, kind, at, *, quote=None,
              contract=None, stop=None, target=None):
        identity(account); identity(request); at = clock(at)
        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError('A nonnegative revision is required.')
        if kind not in ('RESERVE', 'OBSERVE', 'GAP'):
            raise ValueError('Unsupported synthetic command.')
        if kind == 'RESERVE':
            if not isinstance(contract, dict) or contract.get('source') != 'SYNTHETIC':
                raise ValueError('Only explicitly synthetic contracts are supported.')
            if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in (stop, target)):
                raise ValueError('Explicit positive finite premium stop and target required.')
        if kind != 'GAP' and not isinstance(quote, dict):
            raise ValueError('An explicit synthetic quote is required.')
        payload = encode(dict(kind=kind, at=at.isoformat(), quote=quote, contract=contract,
                              stop=stop, target=target, expected_revision=expected_revision))
        if len(payload.encode()) > 8192:
            raise ValueError('Synthetic command is too large.')
        fingerprint = sha256(payload.encode()).hexdigest()
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            prior = db.execute('SELECT fingerprint,result FROM synthetic_option_commands WHERE account=? AND request=?',
                               (account, request)).fetchone()
            if prior:
                if prior[0] != fingerprint:
                    raise RevisionConflict('Request identifier reused with different content.')
                return json.loads(prior[1])
            row = db.execute('SELECT session_day,revision,state FROM synthetic_option_accounts WHERE id=?', (account,)).fetchone()
            if row is None:
                raise KeyError('Synthetic account not found.')
            if row[1] != expected_revision:
                raise RevisionConflict('Account changed; reload before submitting a new command.')
            if row[1] >= MAX_COMMANDS:
                raise ValueError('Synthetic journal capacity reached; retain this account for review.')
            state = json.loads(row[2])
            if state['last_at'] and at <= datetime.fromisoformat(state['last_at']):
                raise ValueError('Observation time must advance; no retrospective fills.')
            if at.date().isoformat() < row[0]:
                raise ValueError('Observation predates this account session.')
            if kind == 'RESERVE':
                if at.date().isoformat() != row[0]:
                    raise ValueError('New entries are limited to the original account session.')
                state, _ = request_entry(state, contract, quote, at, stop=stop, target=target)
                state['last_at'] = at.isoformat()
            else:
                missed = bool(state['last_at'] and
                              (at-datetime.fromisoformat(state['last_at'])).total_seconds() > MAX_OBSERVATION_GAP_SECONDS)
                state = step(state, quote or {}, at, gap=kind == 'GAP' or missed)
            result = dict(schema=VERSION, revision=row[1]+1, state=state, summary=view(state))
            serialized = encode(result)
            db.execute('INSERT INTO synthetic_option_commands VALUES(?,?,?,?,?,?)',
                       (account, request, fingerprint, row[1]+1, payload, serialized))
            db.execute('UPDATE synthetic_option_accounts SET revision=?,state=? WHERE id=?',
                       (row[1]+1, encode(state), account))
        return result
