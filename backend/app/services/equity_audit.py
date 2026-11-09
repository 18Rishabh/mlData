"""Deterministic evidence audit; never trusts verification claims in uploaded files.

The annual NSE schedule is a reviewed baseline, not a complete amendment feed.
Auditing never removes dates, changes a holdout, or manufactures missing candles.
"""
from datetime import date, datetime, time, timedelta
from app.services.market_data import IST, timestamp
from app.services.equity_research import digest
from app.services.equity_session import BARS, POLICY

VERSION = 'equity-dataset-audit-v1'
CALENDAR = {
    'id': 'nse-cm-2026-annual-71775-v1', 'year': 2026,
    'circular': 'NSE/CMTR/71775', 'published': '2025-12-12',
    'source_url': 'https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf',
    'reviewed_on': '2026-11-05', 'scope': 'ANNUAL_SCHEDULE_ONLY',
    'amendments_reviewed_through': None,
    'holidays': {
        '2026-01-26': 'Republic Day', '2026-03-03': 'Holi',
        '2026-03-26': 'Shri Ram Navami', '2026-03-31': 'Shri Mahavir Jayanti',
        '2026-04-03': 'Good Friday', '2026-04-14': 'Dr. Baba Saheb Ambedkar Jayanti',
        '2026-05-01': 'Maharashtra Day', '2026-05-28': 'Bakri Id',
        '2026-06-26': 'Muharram', '2026-09-14': 'Ganesh Chaturthi',
        '2026-10-02': 'Mahatma Gandhi Jayanti', '2026-10-20': 'Dussehra',
        '2026-11-10': 'Diwali-Balipratipada',
        '2026-11-24': 'Prakash Gurpurb Sri Guru Nanak Dev', '2026-12-25': 'Christmas',
    },
    'special_sessions': {'2026-11-08': 'Muhurat; regular pilot window unsupported'},
}


def calendar_day(day):
    if day.year != CALENDAR['year']:
        return 'UNVERIFIED_YEAR', None
    name = CALENDAR['holidays'].get(day.isoformat())
    if name:
        return 'SCHEDULED_HOLIDAY', name
    if day.isoformat() in CALENDAR['special_sessions']:
        return 'SPECIAL_SESSION_UNSUPPORTED', CALENDAR['special_sessions'][day.isoformat()]
    if day.weekday() >= 5:
        return 'WEEKEND', None
    return 'SCHEDULED_REGULAR', None


def audit_dataset(data, now):
    # Same validation and bounds as the study; imported audit/verified fields ignored.
    from app.services.equity_backtest import dataset
    symbol, identity, _source, dates, _daily, bars = dataset(data, now)
    grouped = {}
    for bar in bars:
        at = timestamp(bar['time']).astimezone(IST)
        grouped.setdefault(at.date().isoformat(), set()).add(at)
    rows = []
    for value in dates:
        day = date.fromisoformat(value)
        start = datetime.combine(day, time(9, 15), IST)
        expected = {start + timedelta(minutes=5*i) for i in range(BARS)}
        observed = grouped.get(value, set())
        missing = sorted(expected-observed)
        status, holiday = calendar_day(day)
        coverage = 'COMPLETE_PREFIX' if not missing else 'MISSING_ALL_BARS' if len(missing) == BARS else 'PARTIAL_PREFIX'
        if status == 'SCHEDULED_HOLIDAY':
            coverage = 'HOLIDAY_DATA_CONFLICT' if observed else 'SCHEDULED_HOLIDAY_NO_BARS'
        rows.append({'date': value, 'calendar_status': status, 'holiday': holiday,
                     'coverage': coverage, 'observed_prefix_bars': len(expected & observed),
                     'outside_prefix_bars': len(observed-expected),
                     'missing_prefix_bars': len(missing),
                     'first_missing_at': missing[0].isoformat() if missing else None})
    # Detect omitted internal weekday candidates without adding them to the study.
    first, last = date.fromisoformat(dates[0]), date.fromisoformat(dates[-1])
    declared = set(dates)
    omitted = []
    for i in range((last-first).days+1):
        day = first+timedelta(days=i)
        status, name = calendar_day(day)
        if day.isoformat() not in declared and day.weekday() < 5:
            omitted.append({'date': day.isoformat(), 'calendar_status': status, 'holiday': name})
    counts = {key: sum(r['coverage'] == key for r in rows) for key in (
        'COMPLETE_PREFIX', 'MISSING_ALL_BARS', 'PARTIAL_PREFIX',
        'SCHEDULED_HOLIDAY_NO_BARS', 'HOLIDAY_DATA_CONFLICT')}
    gaps = [r['date'] for r in rows if r['coverage'] in ('MISSING_ALL_BARS', 'PARTIAL_PREFIX')]
    conflicts = [r['date'] for r in rows if r['coverage'] == 'HOLIDAY_DATA_CONFLICT']
    unknown = [r['date'] for r in rows if r['calendar_status'] == 'UNVERIFIED_YEAR']
    actions = []
    if conflicts:
        actions.append('Resolve candles on scheduled holidays against exchange amendments: '+', '.join(conflicts)+'.')
    if gaps:
        actions.append('Obtain or investigate missing pilot-window candles: '+', '.join(gaps)+'. Absence does not establish a holiday.')
    if omitted:
        actions.append('Review omitted weekday candidates inside the declared span; they are not added to the study.')
    if unknown:
        actions.append('Supply a reviewed exchange schedule for the uncovered year; uploaded verification claims are not trusted.')
    actions.extend(['Verify dated symbol/security-ID/ISIN continuity and corporate-action adjustment coverage.',
                    'Review exchange amendments and special sessions before treating this annual schedule as a complete calendar.'])
    return {'schema': VERSION, 'session_policy': POLICY, 'symbol': symbol,
            'spec_sha256': digest({'audit': VERSION, 'calendar': CALENDAR, 'session_policy': POLICY}),
            'generated_at': now.isoformat(), 'data_sha256': digest(data),
            'calendar': {**CALENDAR, 'sha256': digest(CALENDAR)},
            'summary': {**counts, 'declared_dates': len(dates), 'unverified_calendar_dates': len(unknown),
                        'omitted_weekday_candidates': len(omitted)},
            'sessions': rows, 'omitted_dates': omitted,
            'identity': {'status': 'HISTORICAL_CONTINUITY_UNVERIFIED',
                         'symbol': symbol, 'security_id': identity['security_id'], 'isin': identity['isin']},
            'adjustments': {'status': 'UNVERIFIED', 'detail': 'No independently verified corporate-action or adjusted-price coverage.'},
            'source_claims_trusted': False, 'live_execution_qualified': False,
            'next_actions': actions,
            'limits': ['Annual schedule only; subsequent emergency closures, amendments and historical session hours are not verified.',
                       'Holiday labels are evidence annotations. Declared dates, model results and chronological split remain unchanged.',
                       'Coverage checks candle timestamps, not price authenticity, quote liquidity or executable fills.',
                       'Omission check covers only the first through last declared date, not an independently verified universe or requested period.']}
