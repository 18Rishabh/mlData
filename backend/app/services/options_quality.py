"""Bounded audit of recorded observations; never certifies strategy or fill quality."""
from datetime import datetime, time as day_time, timedelta
import json
import math
import time

from app.services.equity_audit import calendar_day
from app.services.market_data import IST, timestamp
from app.services.options_qualification import new_qualification, observe_qualification, qualification_report


def book_issues(quote):
    """Recheck displayed prices; a valid display is not an executable book."""
    def valid_price(value):
        try:
            return (isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value) and value > 0)
        except OverflowError:
            return False

    depth = quote.get('displayed_depth')
    if not isinstance(depth, dict):
        return {'TWO_SIDED_BOOK_UNAVAILABLE'}
    prices, issues = {}, set()
    for side in ('buy', 'sell'):
        levels = depth.get(side)
        if not isinstance(levels, list) or len(levels) > 5:
            issues.add('DEPTH_ORDER_INVALID')
            levels = []
        values = []
        for level in levels:
            value = level.get('price') if isinstance(level, dict) else None
            if valid_price(value):
                values.append(value)
            elif value is not None:
                issues.add('DEPTH_ORDER_INVALID')
        if any((a <= b if side == 'buy' else a >= b) for a, b in zip(values, values[1:])):
            issues.add('DEPTH_ORDER_INVALID')
        first = levels[0].get('price') if levels and isinstance(levels[0], dict) else None
        prices[side] = first if valid_price(first) else None
    if prices['buy'] is None or prices['sell'] is None:
        issues.add('TWO_SIDED_BOOK_UNAVAILABLE')
    elif prices['buy'] >= prices['sell']:
        issues.add('LOCKED_OR_CROSSED_BOOK')
    return issues


def build_report(evidence, day, now, max_events=20000, max_bytes=256*1024*1024):
    start = datetime.combine(day, day_time(), IST)
    end = start+timedelta(days=1)
    opening = start.replace(hour=9, minute=15)
    closing = start.replace(hour=15, minute=30)
    calendar = calendar_day(day)[0]
    expected = (max(0, min(375, int((min(now, closing)-opening).total_seconds()//60)))
                if calendar == 'SCHEDULED_REGULAR' else None)
    counts = dict(events=0, chain_snapshots=0, quote_batches=0, quote_observations=0,
        missing_quotes=0, missing_trade_times=0, stale_or_future_trades=0,
        invalid_displayed_books=0, missing_two_sided_books=0,
        unknown_oi=0, unknown_volume=0, missing_chain_source_times=0, stale_or_future_chain_source_times=0,
        stale_or_missing_index_times=0, gap_events=0, detected_failures=0,
        process_starts=0, malformed_events=0, clock_regressions=0)
    contracts, minutes = {}, set()
    qualification = new_qualification()
    unassigned = 0
    first = last = None
    truncated, consumed, high_watermark, cursor = False, 0, 0, 0
    began = time.monotonic()
    if evidence.enabled and evidence.path.exists():
        # Short autocommit reads release SQLite's read lock between pages. Pin the
        # sequence watermark so concurrent writes cannot make the audit endless.
        with evidence.connect() as db:
            high_watermark = db.execute('SELECT coalesce(max(sequence),0) FROM events').fetchone()[0]
        while cursor < high_watermark:
            with evidence.connect() as db:
                rows = db.execute('''SELECT sequence,kind,known_at,payload FROM events
                    WHERE sequence>? AND sequence<=? AND julianday(known_at)>=julianday(?)
                    AND julianday(known_at)<julianday(?) ORDER BY sequence LIMIT 10''',
                    (cursor, high_watermark, start.isoformat(), end.isoformat())).fetchall()
            if not rows:
                break
            for sequence, kind, known_at, text in rows:
                if counts['events'] >= max_events or consumed+len(text.encode()) > max_bytes or time.monotonic()-began > 8:
                    truncated = True
                    break
                cursor = sequence
                consumed += len(text.encode())
                counts['events'] += 1
                try:
                    payload = json.loads(text)
                    known = timestamp(known_at)
                    if not isinstance(payload, dict) or known is None:
                        raise ValueError('Malformed event')
                    if known > now:
                        counts['clock_regressions'] += 1
                        raise ValueError('Future observation')
                    if kind == 'CAPTURE_START':
                        counts['process_starts'] += 1
                    elif kind == 'GAP':
                        counts['gap_events'] += 1
                        value = payload.get('count')
                        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                            counts['detected_failures'] += value
                    elif kind == 'CHAIN_SNAPSHOT':
                        if payload.get('source_kind') != 'BROKER_NORMALIZED' or payload.get('provider') not in ('dhan', 'upstox'):
                            raise ValueError('Untrusted source')
                        if not isinstance(payload.get('chain'), dict) or not isinstance(payload.get('index_quote'), dict):
                            raise ValueError('Invalid chain snapshot')
                        counts['chain_snapshots'] += 1
                        chain_source = timestamp(payload['chain'].get('source_at'))
                        if chain_source is None:
                            counts['missing_chain_source_times'] += 1
                        elif not 0 <= (known-chain_source).total_seconds() <= 15:
                            counts['stale_or_future_chain_source_times'] += 1
                        source = timestamp(payload.get('index_quote', {}).get('source_at'))
                        if source is None or not 0 <= (known-source).total_seconds() <= 15:
                            counts['stale_or_missing_index_times'] += 1
                    elif kind == 'EXACT_QUOTES':
                        if payload.get('source_kind') != 'SAMPLED_REST' or payload.get('provider') != 'dhan':
                            raise ValueError('Untrusted source')
                        quotes = payload.get('quotes')
                        metadata = payload.get('contract_metadata')
                        if not isinstance(quotes, list) or not 1 <= len(quotes) <= 14 or not isinstance(metadata, list):
                            raise ValueError('Invalid quote batch')
                        # Validate the whole batch before changing any counters. A
                        # malformed later quote must not leave partial good evidence.
                        for row in metadata + quotes:
                            if (not isinstance(row, dict) or not isinstance(row.get('security_id'), str)
                                    or not row['security_id']):
                                raise ValueError('Invalid contract identity')
                        for quote in quotes:
                            issues = quote.get('issues', [])
                            if not isinstance(issues, list) or not all(isinstance(issue, str) for issue in issues):
                                raise ValueError('Invalid quote issue flags')
                        ids = {r['security_id'] for r in metadata}
                        if len(ids) != len(metadata) or len(ids) != len(quotes) or {q['security_id'] for q in quotes} != ids:
                            raise ValueError('Contract identity mismatch')
                        if len(set(contracts)|ids) > 512:
                            truncated = True
                            break
                        counts['quote_batches'] += 1
                        unassigned += observe_qualification(qualification, metadata, quotes, known)
                        first = min(first, known) if first else known
                        last = max(last, known) if last else known
                        if opening <= known < closing:
                            minutes.add(int((known-opening).total_seconds()//60))
                        for q in quotes:
                            record = contracts.setdefault(q['security_id'], dict(security_id=q['security_id'],
                                observations=0, missing_quotes=0, longest_observed_gap_seconds=None, last_received_at=None))
                            record['observations'] += 1
                            counts['quote_observations'] += 1
                            issues = set(q.get('issues', [])) | book_issues(q)
                            received = timestamp(q.get('received_at'))
                            trade = timestamp(q.get('last_trade_at'))
                            if trade is None:
                                issues.add('TRADE_TIME_UNAVAILABLE')
                            elif received is None or not 0 <= (received-trade).total_seconds() <= 15:
                                issues.add('TRADE_TIME_STALE_OR_FUTURE')
                            if received is None or not 0 <= (known-received).total_seconds() <= 15:
                                counts['clock_regressions'] += 1
                            for counter, issue in [('missing_quotes','QUOTE_MISSING'), ('missing_trade_times','TRADE_TIME_UNAVAILABLE'),
                                    ('stale_or_future_trades','TRADE_TIME_STALE_OR_FUTURE'),
                                    ('missing_two_sided_books','TWO_SIDED_BOOK_UNAVAILABLE')]:
                                counts[counter] += issue in issues
                            counts['invalid_displayed_books'] += bool(set(issues)&{'LOCKED_OR_CROSSED_BOOK','DEPTH_ORDER_INVALID'})
                            counts['unknown_oi'] += q.get('oi') is None
                            counts['unknown_volume'] += q.get('volume') is None
                            record['missing_quotes'] += 'QUOTE_MISSING' in issues
                            previous = timestamp(record['last_received_at'])
                            if received and previous:
                                gap = (received-previous).total_seconds()
                                if gap < 0:
                                    counts['clock_regressions'] += 1
                                else:
                                    record['longest_observed_gap_seconds'] = max(record['longest_observed_gap_seconds'] or 0, gap)
                            if received:
                                record['last_received_at'] = received.isoformat()
                except (ValueError, TypeError, KeyError, AttributeError):
                    counts['malformed_events'] += 1
            if truncated:
                break
    storage = evidence.storage_status()
    issue_count = sum(counts[k] for k in ('missing_quotes','missing_trade_times','stale_or_future_trades',
        'invalid_displayed_books','missing_two_sided_books','stale_or_missing_index_times','missing_chain_source_times',
        'stale_or_future_chain_source_times',
        'gap_events','malformed_events','clock_regressions'))
    state = ('PARTIAL_AUDIT' if truncated else 'DATA_ISSUES' if issue_count else
             'COLLECTING_UNQUALIFIED' if counts['quote_batches'] else
             'AWAITING_DATA' if calendar == 'SCHEDULED_REGULAR' else 'AWAITING_REGULAR_SESSION')
    return dict(schema='options-quality-v1', date=day.isoformat(), generated_at=now.isoformat(),
        state=state, calendar_status=calendar, calendar_scope='ANNUAL_SCHEDULE_ONLY',
        counts=counts, scanned_bytes=consumed, high_watermark=high_watermark, partial=truncated,
        first_quote_batch_at=first.isoformat() if first else None, last_quote_batch_at=last.isoformat() if last else None,
        minutes_with_quote_samples=len(minutes), elapsed_regular_minutes=expected,
        contracts=list(contracts.values()), storage=storage,
        qualification=qualification_report(qualification, unassigned, truncated),
        market_paper_qualified=False, probability_available=False,
        limits=['Sampled observations do not establish continuous coverage or executable fills.',
            'Book source time, historical lot validity and tick-price units remain unverified.',
            'Chain source times are checked against recording time using a 15-second audit window; source clock semantics remain unverified.',
            'Unknown chain source time is not exchange freshness; process-local pending gaps may not yet be durable.',
            'Observed gaps omit periods before the first and after the last sample; minute counts are not completeness certification.'])
