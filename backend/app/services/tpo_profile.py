"""Market profile (TPO) for a session: letter brackets per price bin, POC, value area, initial balance.

Roadmap 4.4, the TPO part. Each bar belongs to a time bracket (default 30 minutes from the session
open). For each price bin the bar's range covers, that bracket's letter is recorded once. The count of
letters per bin is the TPO count. The point of control (POC) is the bin with the most TPOs (ties go
to the lower price). The value area is the band around the POC holding about 70% of TPOs, grown one
bin at a time toward the side with more TPOs. The initial balance is the high and low of the first
two brackets (the first hour by default).

Bars with missing time or prices, or with high below low, are excluded and counted. They are never
treated as zero. Bars outside the session window are excluded and counted as OUTSIDE_SESSION.
If no bar is usable the result is None. The bin size is a required input, not a default: it should
match the instrument's tick or the chosen price grid.
"""
from datetime import datetime
from math import floor, isfinite

VALUE_AREA_SHARE = 0.70
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SESSION_OPEN_MINUTE = 9 * 60 + 15   # 09:15 IST
SESSION_CLOSE_MINUTE = 15 * 60 + 30  # 15:30 IST


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def _minute_of_day(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value.hour * 60 + value.minute


def _bracket_label(index):
    return LETTERS[index] if index < len(LETTERS) else f"[{index}]"


def tpo_profile(bars, bin_size, bracket_minutes=30, session_open=SESSION_OPEN_MINUTE,
                session_close=SESSION_CLOSE_MINUTE):
    if not _num(bin_size) or bin_size <= 0 or type(bracket_minutes) is not int or bracket_minutes < 1:
        return None
    if not bars:
        return None
    excluded = {"NO_TIME": 0, "BAD_RANGE": 0, "OUTSIDE_SESSION": 0}
    usable = []  # (bracket_index, low, high)
    for bar in bars:
        minute = _minute_of_day(bar.get("time"))
        high, low = bar.get("high"), bar.get("low")
        if minute is None:
            excluded["NO_TIME"] += 1
            continue
        if not (_num(high) and _num(low)) or high < low:
            excluded["BAD_RANGE"] += 1
            continue
        if not (session_open <= minute < session_close):
            excluded["OUTSIDE_SESSION"] += 1
            continue
        usable.append(((minute - session_open) // bracket_minutes, low, high))
    if not usable:
        return None

    lo = min(u[1] for u in usable)
    hi = max(u[2] for u in usable)
    # Bin index is measured from the lowest price in use, so bins start at lo.
    n_bins = max(1, floor((hi - lo) / bin_size) + 1)
    letters = [set() for _ in range(n_bins)]
    for bracket, low, high in usable:
        first = floor((low - lo) / bin_size)
        last = max(first, floor((high - lo) / bin_size))
        for b in range(first, min(last, n_bins - 1) + 1):
            letters[b].add(bracket)
    counts = [len(s) for s in letters]
    total = sum(counts)
    if total == 0:
        return None

    poc = max(range(n_bins), key=lambda b: (counts[b], -b))
    lo_idx = hi_idx = poc
    held = counts[poc]
    while held < VALUE_AREA_SHARE * total and (lo_idx > 0 or hi_idx < n_bins - 1):
        below = counts[lo_idx - 1] if lo_idx > 0 else -1
        above = counts[hi_idx + 1] if hi_idx < n_bins - 1 else -1
        if above >= below:
            hi_idx += 1
            held += counts[hi_idx]
        else:
            lo_idx -= 1
            held += counts[lo_idx]

    def price(index):
        return round(lo + index * bin_size, 2)

    brackets = sorted({b for s in letters for b in s})
    ib_brackets = [b for b in brackets if b < 2]
    initial_balance = None
    if len(ib_brackets) == 2:
        ib = [u for u in usable if u[0] in (0, 1)]
        initial_balance = {"high": round(max(u[2] for u in ib), 2),
                           "low": round(min(u[1] for u in ib), 2)}

    return {
        "poc": price(poc),
        "value_area_high": round(lo + (hi_idx + 1) * bin_size, 2),
        "value_area_low": price(lo_idx),
        "value_area_share": round(held / total, 4),
        "initial_balance": initial_balance,
        "bin_size": bin_size, "bracket_minutes": bracket_minutes,
        "brackets_used": len(brackets), "bracket_labels": [_bracket_label(b) for b in brackets],
        "tpo_count": total, "bars_used": len(usable), "excluded": excluded,
        "profile": [{"price": price(i), "letters": "".join(_bracket_label(b) for b in sorted(letters[i]))}
                    for i in range(n_bins) if letters[i]],
    }
