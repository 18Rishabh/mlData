"""Offline audit of an exported equity paper recording; no network access."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app.services.equity_replay import MAX_BYTES, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recording', type=Path)
    parser.add_argument('output', type=Path, help='New JSON file; existing files are never overwritten.')
    args = parser.parse_args()
    try:
        with args.recording.open('rb') as source:
            data = source.read(MAX_BYTES+1)
        if len(data) > MAX_BYTES:
            raise ValueError('Recording too large.')
        def reject(value):
            raise ValueError('Nonfinite JSON is unsupported.')
        report = replay(json.loads(data, parse_constant=reject))
        with args.output.open('x', encoding='utf-8') as target:
            json.dump(report, target, indent=2, allow_nan=False)
            target.write('\n')
    except (OSError, ValueError, RecursionError):
        parser.exit(1, 'Replay failed: invalid/incomplete input or output unavailable. Existing files were preserved.\n')
    print('Paper recording replay verified. Research only; live execution is not qualified.')


if __name__ == '__main__':
    main()
