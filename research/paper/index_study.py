"""Offline Indian index bar study. No broker access, fills or option P&L."""
import argparse
import hashlib
import json
import math
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median

IST = timezone(timedelta(hours=5, minutes=30))
VERSION = 'index-orb-15m-two-closes-v1'
HORIZONS = (5, 15, 30)
MINUTE = timedelta(minutes=1)
SYMBOLS = {'NIFTY': 'NSE', 'BANKNIFTY': 'NSE', 'SENSEX': 'BSE'}


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('Timezone-aware timestamps required')
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.utcoffset() is None:
        raise ValueError('Timezone-aware timestamps required')
    return result


def price(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= 1e9:
        raise ValueError('Finite positive numeric OHLC required')
    return float(value)


def import_dhan_chart(metadata, response):
    """Normalize a saved columnar chart; never fetch data or infer timestamp units."""
    if not isinstance(metadata, dict) or 'bars' in metadata:
        raise ValueError('Chart import requires metadata without a bars field')
    if not isinstance(metadata.get('source'), dict) or metadata['source'].get('timestamp_kind') != 'BAR_START_EPOCH_SECONDS':
        raise ValueError('Declare BAR_START_EPOCH_SECONDS after checking the export source')
    if not isinstance(response, dict) or response.get('status', 'success') != 'success':
        raise ValueError('Successful saved Dhan chart response required')
    data = response.get('data', response)
    keys = ('timestamp', 'open', 'high', 'low', 'close')
    if not isinstance(data, dict) or any(not isinstance(data.get(key), list) for key in keys):
        raise ValueError('Saved chart needs timestamp/open/high/low/close arrays')
    size = len(data['timestamp'])
    if size > 100000 or any(len(data[key]) != size for key in keys):
        raise ValueError('Bounded equal-length columnar chart arrays required')
    bars = []
    for i, epoch in enumerate(data['timestamp']):
        if type(epoch) not in (int, float) or not math.isfinite(epoch) or epoch != int(epoch):
            raise ValueError('Explicit integer epoch seconds required')
        at = datetime.fromtimestamp(epoch, timezone.utc)
        bars.append({'start_at': at.isoformat(), **{key: data[key][i] for key in keys[1:]}})
    return {**metadata, 'bars': bars}


def study(document):
    if not isinstance(document, dict) or document.get('schema') != 'index-study-input-v1':
        raise ValueError('Choose an index-study-input-v1 document')
    symbol = document.get('symbol')
    if symbol not in SYMBOLS or document.get('exchange') != SYMBOLS[symbol]:
        raise ValueError('Matching supported Indian index and exchange required')
    if document.get('data_kind') not in ('SYNTHETIC', 'HISTORICAL_BARS'):
        raise ValueError('Explicit SYNTHETIC or HISTORICAL_BARS data kind required')
    source = document.get('source')
    if not isinstance(source, dict) or not isinstance(source.get('name'), str) or not 1 <= len(source['name'].strip()) <= 200:
        raise ValueError('Named input dataset required')
    retrieved = timestamp(source.get('retrieved_at'))
    if source.get('availability_assumption') != 'BAR_END_ASSUMED':
        raise ValueError('Explicit BAR_END_ASSUMED historical availability assumption required')
    as_of = timestamp(document.get('as_of'))
    sessions, bars = document.get('sessions'), document.get('bars')
    if not isinstance(sessions, list) or not 1 <= len(sessions) <= 1000:
        raise ValueError('Supply 1 to 1000 dated session windows')
    if not isinstance(bars, list) or len(bars) > 100000:
        raise ValueError('Supply at most 100000 one-minute bars')
    windows = {}
    previous = None
    for session in sessions:
        if not isinstance(session, dict):
            raise ValueError('Session objects required')
        day = session['date']
        if date.fromisoformat(day).isoformat() != day or day in windows:
            raise ValueError('Unique ISO session dates required')
        start, end = (timestamp(session[k]) for k in ('open_at', 'close_at'))
        if any(t.second or t.microsecond for t in (start, end)):
            raise ValueError('Session boundaries must be whole minutes')
        if any(t.astimezone(IST).date().isoformat() != day for t in (start, end)):
            raise ValueError('Session boundaries must match their IST date')
        if not 17 * MINUTE <= end - start <= 480 * MINUTE or (previous and start < previous):
            raise ValueError('Ordered non-overlapping session windows of 17 to 480 minutes required')
        windows[day] = (start, end, {})
        previous = end
    previous = None
    excluded = 0
    for bar in bars:
        if not isinstance(bar, dict):
            raise ValueError('Bar objects required')
        start = timestamp(bar['start_at'])
        if previous is not None and start <= previous:
            raise ValueError('Bars must be unique and strictly chronological')
        previous = start
        day = start.astimezone(IST).date().isoformat()
        if day not in windows:
            raise ValueError('Every bar needs a supplied dated session')
        opening, closing, rows = windows[day]
        if start.second or start.microsecond or not opening <= start < closing:
            raise ValueError('Bar outside session or off the one-minute grid')
        values = {key: price(bar[key]) for key in ('open', 'high', 'low', 'close')}
        if not values['low'] <= min(values['open'], values['close']) <= max(values['open'], values['close']) <= values['high']:
            raise ValueError('Inconsistent OHLC')
        if start + MINUTE > retrieved:
            raise ValueError('Dataset retrieval predates supplied bar completion')
        if start + MINUTE > as_of:
            excluded += 1
            continue
        rows[start] = values
    outcomes = []
    for day, (opening, closing, rows) in windows.items():
        result = {'date': day, 'status': 'unavailable', 'reason': None,
                  'completed_bars': len(rows), 'expected_bars': int((closing-opening)/MINUTE),
                  'signal_at': None, 'direction': None, 'reference_close': None,
                  'opening_high': None, 'opening_low': None, 'horizons': {}}
        outcomes.append(result)
        opening_rows = [rows.get(opening + i * MINUTE) for i in range(15)]
        if any(row is None for row in opening_rows):
            result['reason'] = 'opening_range_missing_or_incomplete'
            continue
        high, low = max(row['high'] for row in opening_rows), min(row['low'] for row in opening_rows)
        result.update(opening_high=high, opening_low=low)
        at = opening + 15 * MINUTE
        prior_direction = None
        signal = None
        while at + MINUTE <= min(closing, as_of):
            row = rows.get(at)
            if row is None:
                result['reason'] = 'gap_before_signal'
                break
            direction = 'UP' if row['close'] > high else 'DOWN' if row['close'] < low else None
            if direction is not None and direction == prior_direction:
                signal = at + MINUTE
                result.update(status='signal', signal_at=signal.isoformat(), direction=direction,
                              reference_close=row['close'])
                break
            prior_direction = direction
            at += MINUTE
        if signal is None:
            if result['reason'] is None:
                result.update(status='no_signal' if as_of >= closing else 'pending',
                              reason='no_two_consecutive_closes' if as_of >= closing else 'session_not_complete')
            continue
        sign, reference = (1 if result['direction'] == 'UP' else -1), result['reference_close']
        for horizon in HORIZONS:
            until = signal + horizon * MINUTE
            value = {'status': 'measured', 'directional_points': None,
                     'favourable_points': None, 'adverse_points': None}
            result['horizons'][str(horizon)] = value
            if until > closing:
                value['status'] = 'session_censored'
                continue
            if until > as_of:
                value['status'] = 'pending'
                continue
            following = [rows.get(signal + i * MINUTE) for i in range(horizon)]
            if any(row is None for row in following):
                value['status'] = 'missing_bars'
                continue
            move = sign * (following[-1]['close'] - reference)
            favourable = max(0, max(sign * (row['high' if sign == 1 else 'low'] - reference) for row in following))
            adverse = max(0, max(-sign * (row['low' if sign == 1 else 'high'] - reference) for row in following))
            value.update(directional_points=move, favourable_points=favourable, adverse_points=adverse)
    totals = {}
    for horizon in HORIZONS:
        values = [row['horizons'][str(horizon)] for row in outcomes if row['status'] == 'signal']
        measured = [value for value in values if value['status'] == 'measured']
        totals[str(horizon)] = {'coverage': dict(Counter(value['status'] for value in values)),
                               'measured': len(measured),
                               **{f'median_{key}': median(value[key] for value in measured) if measured else None
                                  for key in ('directional_points', 'favourable_points', 'adverse_points')}}
    return {'schema': 'index-study-report-v1', 'mode': 'INDEX_STUDY', 'symbol': symbol,
            'exchange': SYMBOLS[symbol], 'data_kind': document['data_kind'], 'as_of': as_of.isoformat(),
            'source': {key: source[key] for key in ('name', 'retrieved_at', 'availability_assumption')}, 'strategy_version': VERSION,
            'rule': 'First 15 completed 1m bars; first two consecutive closes strictly outside the same range boundary; one signal per supplied session.',
            'session_coverage': dict(Counter(row['status'] for row in outcomes)),
            'excluded_unclosed_bars': excluded, 'summary': totals, 'sessions': outcomes,
            'limitations': ['Index-point observations only; no option returns, fills, account P&L or win probabilities.',
                            'Historical bars are assumed available at bar end; original live availability is unverified.',
                            'Session windows and source attribution are supplied, not exchange-calendar verified.',
                            'Excursions use later bar highs/lows; signal-bar extremes are excluded. Intrabar event order is unknown.',
                            'An offline research rule, distinct from production confirmation rules. No parameter optimization or out-of-sample validation.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--dhan-chart', type=Path, help='Saved columnar chart JSON; input then supplies metadata and sessions without bars')
    parser.add_argument('--output', type=Path, help='Create a new JSON report (never overwrite)')
    args = parser.parse_args()
    try:
        if args.input.stat().st_size > 16 * 1024 * 1024:
            raise ValueError('Input must be at most 16 MiB')
        raw = args.input.read_bytes()
        document = json.loads(raw.decode('utf-8-sig'))
        chart_raw = None
        if args.dhan_chart:
            if args.dhan_chart.stat().st_size > 16 * 1024 * 1024:
                raise ValueError('Chart export must be at most 16 MiB')
            chart_raw = args.dhan_chart.read_bytes()
            document = import_dhan_chart(document, json.loads(chart_raw.decode('utf-8-sig')))
        report = study(document)
        report['input_sha256'] = hashlib.sha256(raw).hexdigest()
        if chart_raw is not None:
            report['chart_sha256'] = hashlib.sha256(chart_raw).hexdigest()
        content = json.dumps(report, indent=2, allow_nan=False)
        if args.output:
            with args.output.open('x', encoding='utf-8') as target:
                target.write(content + '\n')
        else:
            print(content)
    except (ValueError, KeyError, TypeError, OSError, OverflowError):
        parser.exit(2, 'Invalid or unreadable study input/output. Check the documented schema, values and dated coverage; output must not already exist.\n')


if __name__ == '__main__':
    main()
