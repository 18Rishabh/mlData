"""Deterministic cash-equity research. Rankings are not calibrated probabilities."""
from datetime import datetime, timedelta
import hashlib
import json
import math
import re
from app.services.market_data import IST, timestamp

VERSION = 'nse-cash-orb-paper-v2'
DEFAULT_SYMBOLS = ['HDFCBANK', 'ICICIBANK', 'INFY', 'RELIANCE', 'TCS']


def watchlist(value):
    values = value.split(',') if isinstance(value, str) else value
    if not isinstance(values, list) or not 1 <= len(values) <= 10:
        raise ValueError('Choose between 1 and 10 NSE cash symbols.')
    result = [s.strip().upper() if isinstance(s, str) else '' for s in values]
    if len(set(result)) != len(result) or any(not re.fullmatch(r'[A-Z0-9&.-]{1,20}', s) for s in result):
        raise ValueError('Use unique NSE symbols, separated by commas.')
    return sorted(result)


def finite(value, positive=False):
    return type(value) in (int, float) and math.isfinite(value) and (value > 0 if positive else True)


def age_ok(value, now, seconds):
    at = timestamp(value)
    return at is not None and 0 <= (now-at).total_seconds() <= seconds


def valid_bars(bars):
    if not isinstance(bars, list) or len(bars) > 20000:
        raise ValueError('Bounded OHLCV bars required.')
    prior = None
    for b in bars:
        at = timestamp(b.get('time'))
        if not at or prior and at <= prior:
            raise ValueError('Candle timestamps must be ordered and unique.')
        if any(not finite(b.get(k), True) for k in ('open', 'high', 'low', 'close')):
            raise ValueError('Finite positive OHLC required.')
        if b['high'] < max(b['open'], b['low'], b['close']) or b['low'] > min(b['open'], b['high'], b['close']):
            raise ValueError('Invalid OHLC range.')
        if b.get('volume') is not None and (not finite(b['volume']) or b['volume'] < 0):
            raise ValueError('Volume must be nonnegative or unavailable.')
        prior = at
    return bars


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def ema(values, period):
    if len(values) < period:
        return None
    result = sum(values[:period])/period
    for value in values[period:]:
        result += 2/(period+1)*(value-result)
    return result


def opening_signal(bars, day):
    """First strict two-close break of first three complete 5m bars; gaps block."""
    start = datetime.combine(day, datetime.min.time(), IST).replace(hour=9, minute=15)
    today = [b for b in bars if timestamp(b['time']).astimezone(IST).date() == day]
    if len(today) < 5:
        return None
    high, low = max(b['high'] for b in today[:3]), min(b['low'] for b in today[:3])
    for index, bar in enumerate(today):
        if timestamp(bar['time']) != start+timedelta(minutes=5*index):
            return None
        if index >= 4 and today[index-1]['close'] > high and bar['close'] > high:
            return {'id': f'{day}:{bar["time"]}:UP', 'known_at': (timestamp(bar['time'])+timedelta(minutes=5)).isoformat(),
                    'direction': 'UP', 'trigger': high, 'stop': low,
                    'note': 'First 15-minute range, then two strict completed 5m closes above it.'}
    return None


def analyze(symbol, identity, daily, intraday, quote, now):
    valid_bars(daily); valid_bars(intraday)
    day = now.astimezone(IST).date()
    # Exclude forming/current-day daily bars and incomplete intraday candles.
    daily = [b for b in daily if timestamp(b['time']).astimezone(IST).date() < day]
    closed = [b for b in intraday if timestamp(b['time'])+timedelta(minutes=5) <= now]
    current = [b for b in closed if timestamp(b['time']).astimezone(IST).date() == day]
    closes = [b['close'] for b in daily]
    fast, slow = ema(closes, 20), ema(closes, 50)
    momentum = (closes[-1]/closes[-21]-1)*100 if len(closes) >= 21 else None
    recent = daily[-20:]
    turnover = sum(b['close']*b['volume'] for b in recent)/20 if len(recent) == 20 and all(b.get('volume') is not None for b in recent) else None
    bid, ask = quote.get('bid'), quote.get('ask')
    spread = (ask-bid)/((ask+bid)/2)*100 if finite(bid, True) and finite(ask, True) and ask >= bid else None
    signal = opening_signal(current, day)
    latest = current[-1] if current else None
    end = (timestamp(latest['time'])+timedelta(minutes=5)).isoformat() if latest else None
    blockers = []
    if not identity or identity.get('verified_date') != day.isoformat():
        blockers.append('Current NSE EQ instrument identity unavailable.')
    if len(daily) < 50 or fast is None or slow is None:
        blockers.append('At least 50 completed daily bars required.')
    if not daily or (day-timestamp(daily[-1]['time']).astimezone(IST).date()).days > 7:
        blockers.append('Latest completed daily history is missing or too old.')
    if turnover is None:
        blockers.append('20-session turnover unavailable.')
    if not age_ok(quote.get('received_at'), now, 15) or not age_ok(quote.get('last_trade_at'), now, 15):
        blockers.append('Recent quote receipt and last-trade time required.')
    if spread is None:
        blockers.append('Usable two-sided quote unavailable.')
    if not end or not age_ok(end, now, 180):
        blockers.append('Recent completed current-session 5m candle required.')
    start = datetime.combine(day, datetime.min.time(), IST).replace(hour=9, minute=15)
    if not current or any(timestamp(b['time']) != start+timedelta(minutes=5*i) for i, b in enumerate(current)):
        blockers.append('Current-session 5m coverage has gaps or starts late.')
    supports = []
    if fast is not None and slow is not None and closes[-1] > fast > slow:
        supports.append('Completed daily close > EMA20 > EMA50.')
    if momentum is not None and momentum > 0:
        supports.append('Positive 20-bar daily price change.')
    if signal:
        supports.append('Two completed closes broke the first 15-minute range.')
    # Transparent, fixed heuristic. Critical missing evidence never gets reweighted.
    score = (40 if len(supports) and supports[0].startswith('Completed') else 0)+(25 if momentum is not None and momentum > 0 else 0)+(35 if signal else 0)
    return {'symbol': symbol, 'identity': identity, 'as_of': now.isoformat(), 'daily_as_of': daily[-1]['time'] if daily else None,
            'last_closed_at': end, 'last_close': latest['close'] if latest else None,
            'daily_ema20': fast, 'daily_ema50': slow, 'momentum_20_pct': momentum,
            'average_turnover_20': turnover, 'spread_pct': spread, 'quote': quote, 'signal': signal,
            'score': score if not blockers else None, 'status': 'RESEARCH_CANDIDATE' if not blockers and score == 100 else 'WATCH' if not blockers else 'BLOCKED',
            'supports': supports, 'blockers': blockers,
            'source_hash': digest({'daily': daily, 'intraday': closed}),
            'fundamentals': {'status': 'UNAVAILABLE', 'note': 'No verified financial statements or valuation inputs loaded. Technical ranking is not company valuation.'}}
