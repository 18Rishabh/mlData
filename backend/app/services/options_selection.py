"""Expiry rollover and ATM-relative strike selection for historical option backtests.

Both rules are applied with the expiry list and the spot as they stood on the given date.
Nothing is taken from today's calendar. A date with no usable list returns None.

- Expiry: the nearest expiry on or after the as-of date. On the expiry day itself, the contract
  rolls to the next expiry once the session has closed (15:30 IST), so an expiring contract is
  never selected after its last trade.
- Strike: the listed strike nearest to spot, with ties going to the lower strike. Dhan's expired
  strikes are ATM-relative, so the strike drifts across timestamps. The selected strike is returned
  with its distance from spot, so that callers can see the drift.
"""
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SESSION_CLOSE = time(15, 30)


def _parse_expiries(expiries):
    out = []
    for e in expiries or []:
        if type(e) is date:
            out.append(e)
            continue
        try:
            out.append(date.fromisoformat(e))
        except (TypeError, ValueError):
            return None
    return sorted(set(out))


def select_expiry(expiries, as_of: datetime):
    """Return the expiry date to trade on, or None if none is valid."""
    if type(as_of) is not datetime or as_of.tzinfo is None:
        return None
    parsed = _parse_expiries(expiries)
    if not parsed:
        return None
    local = as_of.astimezone(IST)
    today = local.date()
    closed = local.time() >= SESSION_CLOSE
    for exp in parsed:
        if exp > today:
            return exp.isoformat()
        if exp == today and not closed:
            return exp.isoformat()
    return None


def select_strike(strikes, spot):
    """Nearest listed strike to spot. Returns dict with strike and distance, or None."""
    if type(spot) not in (int, float) or spot != spot or spot <= 0:
        return None
    clean = []
    for s in strikes or []:
        if type(s) in (int, float) and s == s and s > 0:
            clean.append(float(s))
    if not clean:
        return None
    best = min(sorted(set(clean)), key=lambda k: (abs(k - spot), k))
    return {"strike": best, "distance_points": round(best - spot, 2),
            "distance_pct": round((best - spot) / spot * 100, 4)}
