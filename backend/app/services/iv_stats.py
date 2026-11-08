"""Implied-volatility statistics from recorded history: IV rank, IV percentile and skew.

- iv_rank: where today's ATM IV sits between the lowest and highest value in the lookback (0-100).
- iv_percentile: share of lookback values below today's IV (0-100).
- skew: put IV minus call IV at symmetric offsets from spot. The offset is an assumption (default
  3%), not a delta-matched skew, and the result says so.

These need a history of daily ATM IV that the recorder builds over time. With fewer than
`min_history` usable values the result is None, never a rank computed from a short sample.
Values are in percent (as the chain reports IV). Missing values are skipped, never treated as zero.
"""
from math import isfinite

DEFAULT_MIN_HISTORY = 20
DEFAULT_SKEW_OFFSET = 0.03


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def _usable(history):
    return [v for v in history or [] if _num(v) and v > 0]


def iv_rank(current, history, min_history=DEFAULT_MIN_HISTORY):
    """0-100 position of current IV within the lookback range. None if not computable."""
    if not _num(current) or current <= 0:
        return None
    values = _usable(history)
    if len(values) < min_history:
        return None
    lo, hi = min(values), max(values)
    if hi == lo:
        return None
    rank = (current - lo) / (hi - lo) * 100.0
    return round(min(max(rank, 0.0), 100.0), 2)


def iv_percentile(current, history, min_history=DEFAULT_MIN_HISTORY):
    """0-100 share of past values below current IV. None if not computable."""
    if not _num(current) or current <= 0:
        return None
    values = _usable(history)
    if len(values) < min_history:
        return None
    below = sum(1 for v in values if v < current)
    return round(below / len(values) * 100.0, 2)


def _iv_at(rows, strike, side):
    for row in rows:
        if row.get("strike") == strike:
            value = row.get(side + "_iv")
            return value if _num(value) and value > 0 else None
    return None


def skew_points(rows, spot, offset=DEFAULT_SKEW_OFFSET):
    """Put IV minus call IV at spot*(1-offset) and spot*(1+offset), in IV percentage points.

    Uses the listed strikes nearest to each target. Returns None when either side is missing
    or the spot is invalid. Positive values mean puts are priced richer than calls."""
    if not _num(spot) or spot <= 0 or not _num(offset) or offset <= 0 or not rows:
        return None
    strikes = sorted({r.get("strike") for r in rows if _num(r.get("strike"))})
    if len(strikes) < 2:
        return None
    put_target = min(strikes, key=lambda k: (abs(k - spot * (1 - offset)), k))
    call_target = min(strikes, key=lambda k: (abs(k - spot * (1 + offset)), k))
    put_iv = _iv_at(rows, put_target, "pe")
    call_iv = _iv_at(rows, call_target, "ce")
    if put_iv is None or call_iv is None:
        return None
    return {"skew_points": round(put_iv - call_iv, 4), "put_strike": put_target,
            "call_strike": call_target, "offset_used": offset,
            "note": "Symmetric-offset skew; offset is an assumption, not delta-matched."}
