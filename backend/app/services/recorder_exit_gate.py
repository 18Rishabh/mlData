"""Phase 0 exit gate: has the chain recorder produced five clean regular sessions?

Input: one daily report per IST day, in the shape scripts/recorder_daily_report.py prints
(symbols: snapshots_today, distinct_minutes_today, feed_gaps_over_150s, longest_gap_seconds).
Each day also needs `regular_session` set by the caller: the recorder cannot know exchange
holidays, so the caller decides which days are regular trading days.

A symbol is clean on a day when:
- it has at least MIN_MINUTES distinct recorded minutes (a regular session is about 375),
- it has no feed gap longer than MAX_GAP_SECONDS,
- it has at least one snapshot.

A day is clean when every recorded symbol is clean. The gate PASSes when CLEAN_SESSIONS_REQUIRED
clean regular days exist.

Not evaluated here: the bid/ask null rate. The daily report measures it on the latest snapshot
only, so a per-day figure does not exist yet. The gate says so instead of assuming it is fine.

Thresholds are assumptions taken from the report's cadence (one snapshot per minute) and the
150 s gap used by the daily report. They are echoed in the output.
"""
MIN_MINUTES = 300
MAX_GAP_SECONDS = 150
CLEAN_SESSIONS_REQUIRED = 5


def _symbol_problems(item):
    problems = []
    if not isinstance(item.get("snapshots_today"), int) or item["snapshots_today"] < 1:
        problems.append("NO_SNAPSHOTS")
    minutes = item.get("distinct_minutes_today")
    if not isinstance(minutes, int) or minutes < MIN_MINUTES:
        problems.append("TOO_FEW_MINUTES")
    gaps = item.get("feed_gaps_over_150s")
    longest = item.get("longest_gap_seconds")
    if not isinstance(gaps, int):
        problems.append("GAP_UNKNOWN")
    elif gaps > 0 or (longest is not None and longest > MAX_GAP_SECONDS):
        problems.append("FEED_GAP")
    return problems


def evaluate_day(day_report):
    """Return a dict for one day with clean flag and reasons. Missing fields count as problems."""
    day = day_report.get("day")
    symbols = day_report.get("symbols") or []
    if not day_report.get("regular_session"):
        return {"day": day, "clean": False, "reason": "NOT_REGULAR_SESSION", "symbols": {}}
    if not symbols:
        return {"day": day, "clean": False, "reason": "NO_SYMBOLS", "symbols": {}}
    per_symbol = {}
    for item in symbols:
        per_symbol[item.get("symbol", "?")] = _symbol_problems(item) or ["OK"]
    clean = all(p == ["OK"] for p in per_symbol.values())
    return {"day": day, "clean": clean, "reason": None if clean else "SYMBOL_PROBLEM", "symbols": per_symbol}


def exit_gate(daily_reports):
    """Evaluate every day and report whether the Phase 0 exit gate passes."""
    if not isinstance(daily_reports, list):
        return None
    days = [evaluate_day(r) for r in daily_reports]
    clean_days = [d["day"] for d in days if d["clean"]]
    passed = len(clean_days) >= CLEAN_SESSIONS_REQUIRED
    return {
        "gate": "PASS" if passed else "PENDING",
        "clean_sessions": len(clean_days),
        "required": CLEAN_SESSIONS_REQUIRED,
        "clean_days": clean_days,
        "days": days,
        "thresholds": {"min_minutes": MIN_MINUTES, "max_gap_seconds": MAX_GAP_SECONDS},
        "not_evaluated": ["bid_ask_null_rate_per_day"],
        "note": "Thresholds are assumptions. Regular-session flags are supplied by the caller.",
    }
