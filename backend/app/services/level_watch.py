"""Closed-bar DEMA and known-reference observations; no execution or forecast."""
from datetime import timedelta
from math import isfinite
from app.services.market_data import IST


def ema_series(values, period):
    result = [None] * len(values)
    if period < 1 or len(values) < period or any(not isfinite(v) for v in values):
        return result
    value = sum(values[:period]) / period
    for i in range(period - 1, len(values)):
        if i >= period:
            value += (values[i] - value) * 2 / (period + 1)
        result[i] = value
    return result


def dema_series(values, period):
    first = ema_series(values, period)
    valid = [v for v in first if v is not None]
    second = [None] * (len(values) - len(valid)) + ema_series(valid, period)
    return [2*a-b if a is not None and b is not None else None for a, b in zip(first, second)]


def classify(bars, values, buffer):
    """At most one event per line. Last 3 bars and unrounded line values."""
    if len(bars) < 3 or any(v is None for v in values[-3:]):
        return None
    a, b, c = bars[-3:]
    x, y, z = values[-3:]
    if a.close <= x and b.close > y + buffer and c.close < z - buffer:
        return ('FAILED BREAK ABOVE', 'DOWN', z, 'The prior close above returned below the line.')
    if a.close >= x and b.close < y - buffer and c.close > z + buffer:
        return ('FAILED BREAK BELOW', 'UP', z, 'The prior close below returned above the line.')
    if b.close <= y and c.close > z + buffer:
        return ('CLOSED ABOVE', 'UP', z, 'One buffered close above; follow-through is not established.')
    if b.close >= y and c.close < z - buffer:
        return ('CLOSED BELOW', 'DOWN', z, 'One buffered close below; follow-through is not established.')
    # A moving average calculated at this candle's close was not known at its wick.
    if b.close < y and c.high >= y and c.close < min(y, z) - buffer:
        return ('REJECTED TEST ABOVE', 'DOWN', y, 'Wick reached the prior known line; close stayed below.')
    if b.close > y and c.low <= y and c.close > max(y, z) + buffer:
        return ('HELD TEST BELOW', 'UP', y, 'Wick reached the prior known line; close stayed above.')
    return None


def watch_frame(bars, minutes, frame, levels, now):
    from app.services.structure_engine import wilder_ranges
    as_of = bars[-1].time + timedelta(minutes=minutes) if bars else None
    result = dict(status='UNAVAILABLE', minutes=minutes,
                  as_of=as_of.isoformat() if as_of else None,
                  close=bars[-1].close if bars else None, lines={}, values={},
                  support=[], resistance=[], events=[], buffer=None,
                  reason='Complete history and at least 39 bars are required for DEMA20.')
    if not frame.history_complete:
        result['reason'] = 'History contains a gap; moving averages and events are paused.'
        return result
    closes = [b.close for b in bars]
    series = {'DEMA10': dema_series(closes, 10), 'DEMA20': dema_series(closes, 20),
              'DEMA50': dema_series(closes, 50),
              'EMA50': ema_series(closes, 50), 'EMA200': ema_series(closes, 200)}
    result['lines'] = {name: [{'time': int(b.time.timestamp()), 'value': round(v, 4)}
                            for b, v in list(zip(bars, values))[-240:] if v is not None]
                       for name, values in series.items()}
    result['values'] = {name: round(values[-1], 2) if values and values[-1] is not None else None
                        for name, values in series.items()}
    refs = [dict(name=l.name, price=l.price, kind=l.kind, available_at=l.available_at.isoformat())
            for l in levels if l.kind in ('support', 'resistance') and isfinite(l.price)
            and as_of and l.available_at <= as_of]
    if bars:
        result['support'] = sorted([r for r in refs if r['price'] <= bars[-1].close], key=lambda r: -r['price'])[:2]
        result['resistance'] = sorted([r for r in refs if r['price'] > bars[-1].close], key=lambda r: r['price'])[:2]
    if not as_of or not 0 <= (now-as_of).total_seconds() <= minutes*60+120:
        result['reason'] = 'Historical snapshot; this timeframe is not fresh.'
        return result
    if result['values'].get('DEMA20') is None:
        return result
    result.update(status='READY', reason='Closed-candle observations; periods count candles, not days.')
    if len(bars) < 3 or any((b.time-a.time).total_seconds() != minutes*60 or
            a.time.astimezone(IST).date() != b.time.astimezone(IST).date()
            for a, b in zip(bars[-3:], bars[-2:])):
        result['reason'] = 'Waiting for three adjacent closed candles in this session.'
        return result
    atr = wilder_ranges(bars[:-1])[0]
    if atr is None or atr <= 0:
        result['reason'] = 'Prior ATR unavailable; no buffered event can be evaluated.'
        return result
    buffer = atr * .15
    result['buffer'] = round(buffer, 4)
    candidates = [(name, values, None) for name, values in series.items()]
    for level in levels:
        # Require the level before all candles used, never retrospectively break an OR.
        if level.kind in ('support', 'resistance') and level.available_at <= bars[-3].time:
            candidates.append((level.name, [level.price]*3, level.kind))
    for name, values, kind in candidates:
        event = classify(bars[-3:], values[-3:], buffer)
        if event:
            state, direction, price, explanation = event
            result['events'].append(dict(name=name, state=state, direction=direction,
                price=round(price, 2), reference_kind=kind or 'moving_average',
                minutes=minutes, observed_at=as_of.isoformat(), explanation=explanation))
    return result


def alert_context(research, stamp):
    """Use only events closing at this monitored 5m boundary; 15m is coalesced."""
    frames = getattr(research, 'level_watch', {})
    five = frames.get('5', {})
    if five.get('status') != 'READY' or five.get('as_of') != stamp.isoformat():
        return None
    return {k: five.get(k) for k in ('status', 'as_of', 'close', 'values', 'support', 'resistance', 'buffer')} | {
        'events': [e for key in ('5', '15') for e in frames.get(key, {}).get('events', [])
                   if frames.get(key, {}).get('status') == 'READY' and e.get('observed_at') == stamp.isoformat()]}
