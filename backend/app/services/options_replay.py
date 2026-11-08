"""Bounded offline reproducibility checks. Hashes are not proof of authenticity.

Uses the versioned ledger engine in an isolated temporary database, not a market
feed or the source account. This is not an independent strategy validation.
"""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import tempfile

from app.services.market_data import IST
from app.services.options_ledger import OptionsLedger, VERSION, MAX_COMMANDS, encode, identity
from app.services.options_simulation import VERSION as ENGINE_VERSION

MAX_EXPORT_BYTES = 4 * 1024 * 1024


def verify_export(report):
    try:
        return _verify(report)
    except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError, RecursionError):
        raise ValueError('Synthetic replay rejected: invalid, incomplete or inconsistent export.') from None


def _verify(report):
    if not isinstance(report, dict) or len(encode(report).encode()) > MAX_EXPORT_BYTES:
        raise ValueError('Invalid export.')
    if set(report) != {'schema', 'engine_version', 'ledger_version', 'classification', 'account',
                       'session_day', 'config', 'revision', 'commands', 'final', 'final_sha256'}:
        raise ValueError('Unexpected report fields.')
    if (report['schema'] != 'synthetic-options-export-v1' or report['ledger_version'] != VERSION or
            report['engine_version'] != ENGINE_VERSION or report['classification'] != 'SYNTHETIC_TEST'):
        raise ValueError('Unsupported version or classification.')
    identity(report['account'])
    commands = report['commands']
    if not isinstance(commands, list) or len(commands) > MAX_COMMANDS:
        raise ValueError('Invalid journal length.')
    if type(report['revision']) is not int or report['revision'] != len(commands):
        raise ValueError('Missing journal revisions.')
    day = datetime.strptime(report['session_day'], '%Y-%m-%d').replace(tzinfo=IST)
    if day.date().isoformat() != report['session_day']:
        raise ValueError('Invalid session date.')
    seen = set()
    with tempfile.TemporaryDirectory(prefix='synthetic-options-replay-') as folder:
        ledger = OptionsLedger(Path(folder)/'replay.sqlite3')
        ledger.initialize()
        result = ledger.create(report['account'], report['config'], day)
        for revision, command in enumerate(commands, 1):
            if set(command) != {'request', 'fingerprint', 'revision', 'payload', 'result_sha256'}:
                raise ValueError('Unexpected journal fields.')
            if type(command['revision']) is not int or command['revision'] != revision:
                raise ValueError('Missing or reordered command.')
            request = identity(command['request'])
            if request in seen:
                raise ValueError('Duplicate command.')
            seen.add(request)
            payload = command['payload']
            if set(payload) != {'kind', 'at', 'quote', 'contract', 'stop', 'target', 'expected_revision'}:
                raise ValueError('Unexpected command fields.')
            if sha256(encode(payload).encode()).hexdigest() != command['fingerprint']:
                raise ValueError('Input fingerprint mismatch.')
            if type(payload['expected_revision']) is not int or payload['expected_revision'] != revision-1:
                raise ValueError('Revision mismatch.')
            result = ledger.apply(report['account'], request, revision-1, payload['kind'],
                                  datetime.fromisoformat(payload['at']), quote=payload['quote'],
                                  contract=payload['contract'], stop=payload['stop'], target=payload['target'])
            if sha256(encode(result).encode()).hexdigest() != command['result_sha256']:
                raise ValueError('Intermediate replay mismatch.')
        digest = sha256(encode(result).encode()).hexdigest()
        if digest != report['final_sha256'] or encode(result) != encode(report['final']):
            raise ValueError('Final replay mismatch.')
    return dict(verified=True, classification='SYNTHETIC_TEST', commands_verified=len(commands),
                final_sha256=digest, summary=result['summary'],
                note='Reproduces this engine and supplied inputs only; not authenticated market evidence or independent strategy validation.')
