"""Read-only ledger export and offline replay: python -m app.services.options_ledger_cli."""
import argparse
import json
from pathlib import Path
import sqlite3

from app.services.options_ledger import OptionsLedger, encode
from app.services.options_replay import MAX_EXPORT_BYTES, verify_export


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key.')
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description='Export/verify synthetic observations; never starts an account or places orders.')
    commands = parser.add_subparsers(dest='command', required=True)
    export = commands.add_parser('export')
    export.add_argument('--database', required=True, type=Path)
    export.add_argument('--account', required=True)
    export.add_argument('--output', required=True, type=Path)
    verify = commands.add_parser('verify')
    verify.add_argument('input', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'export':
            report = OptionsLedger(args.database).export(args.account)
            content = encode(report).encode('utf-8')
            if len(content) > MAX_EXPORT_BYTES:
                raise ValueError('Export too large.')
            verified = verify_export(report)
            # Never overwrite an existing export or the source database.
            with args.output.open('xb') as output:
                output.write(content)
            result = {'exported': True, 'verified': True, 'commands_verified': verified['commands_verified']}
        else:
            with args.input.open('rb') as source:
                content = source.read(MAX_EXPORT_BYTES+1)
            if len(content) > MAX_EXPORT_BYTES:
                raise ValueError('Input too large.')
            report = json.loads(content, object_pairs_hook=unique_keys)
            result = verify_export(report)
        print(json.dumps(result, allow_nan=False))
        return 0
    except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, RecursionError):
        print(json.dumps({'ok': False, 'error': 'Export or replay failed. Check the input, account, permissions and output availability.'}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
