"""Observed closed-bar moves around first discovery, never causal attribution."""
from datetime import timedelta, time
import math
from app.services.market_data import IST


def reaction(anchor, now, bars_by_symbol):
    result = dict(anchor_at=anchor.isoformat(), anchor_basis='First seen by this app; speech/event time unverified',
                  as_of=now.isoformat(), indices=[], note='Moves around discovery, not proof the news caused them. No CE/PE recommendation.')
    local = anchor.astimezone(IST)
    if local.weekday() >= 5 or not time(9, 15) <= local.time().replace(tzinfo=None) < time(15, 30):
        return dict(result, status='outside_session', explanation='Discovered outside regular market hours; no same-session reaction measured.')
    # Candle timestamps are starts. The latest completed minute ends at this floor.
    end = anchor.replace(second=0, microsecond=0)
    baseline_start = end - timedelta(minutes=1)
    for symbol in ('NIFTY', 'BANKNIFTY', 'SENSEX'):
        closed = {}
        for bar in bars_by_symbol.get(symbol, []):
            if (bar.time.tzinfo is not None and bar.time.second == 0 and bar.time.microsecond == 0
                    and bar.time + timedelta(minutes=1) <= now
                    and bar.time.astimezone(IST).date() == local.date()
                    and time(9, 15) <= bar.time.astimezone(IST).time().replace(tzinfo=None) < time(15, 30)
                    and math.isfinite(bar.close) and bar.close > 0):
                closed[bar.time] = bar.close
        base = closed.get(baseline_start)
        item = dict(symbol=symbol, baseline=base, baseline_close_at=end.isoformat(), windows=[])
        for minutes in (-5, 5, 15):
            target = baseline_start + timedelta(minutes=minutes)
            lo, hi = sorted((baseline_start, target))
            required = [lo + timedelta(minutes=i) for i in range(abs(minutes)+1)]
            available = base is not None and all(t in closed for t in required)
            status = 'measured' if available else 'pending' if now < target+timedelta(minutes=1) else 'missing_data'
            window = dict(minutes=minutes, status=status)
            if available:
                before, after = (closed[target], base) if minutes < 0 else (base, closed[target])
                window.update(points=round(after-before, 2), percent=round((after/before-1)*100, 3),
                              from_at=(lo+timedelta(minutes=1)).isoformat(), to_at=(hi+timedelta(minutes=1)).isoformat(),
                              from_price=before, to_price=after)
            item['windows'].append(window)
        result['indices'].append(item)
    result['status'] = 'measured' if any(w['status']=='measured' for i in result['indices'] for w in i['windows']) else 'awaiting_data'
    result['explanation'] = 'Completed 1-minute index closes; 5 minutes before and 5/15 minutes after the first-seen minute. Gaps remain unavailable.'
    return result


def reaction_lines(data):
    if not data:
        return ['Market comparison unavailable; no fresh recorded candles.']
    if not data.get('indices'):
        return [data.get('explanation', 'Market comparison unavailable.')]
    lines=[]
    for item in data['indices']:
        parts=[]
        for w in item['windows']:
            label={-5:'before 5m',5:'after 5m',15:'after 15m'}[w['minutes']]
            parts.append(f"{label} {w['percent']:+.2f}% ({w['points']:+.2f} pts)" if w['status']=='measured' else
                         f"{label}: {'pending' if w['status']=='pending' else 'unavailable'}")
        lines.append(item['symbol']+': '+' / '.join(parts))
    return lines
