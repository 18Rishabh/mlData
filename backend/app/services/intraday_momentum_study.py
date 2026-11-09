"""Intraday momentum and expiry-pin study on recorded chain snapshots. Research only, read-only.

Momentum (Gao et al.; Baltussen et al.): does the return from the previous session's close to 15:00 IST
("rest of day") predict the 15:00 -> 15:29 return ("last 30 minutes")? Days are split by total GEX at
15:00. GEX uses Dhan's per-strike gamma and recorded OI with multiplier 1 (relative units: the OI unit
does not change the sign or the ranking). Two sign models are reported:
  - writers_short_both (India default): always negative, so only its size is used (above/below median).
  - calls_positive (US dealer convention): its sign gives the short/long-gamma split used in the papers.
Pin (Ni, Pearson, Poteshman): on expiry days, how far does the 15:29 spot finish from the strike with the
largest total OI at 09:30 (known before the outcome)? Compared with the same measure on non-expiry days.

Missing data is never zero: a day without the previous session's close, a 15:00 or 15:29 snapshot, or
usable gamma/OI is skipped and counted. Small samples are labelled; nothing here is a trading signal.
"""
import json
import sqlite3
import statistics
import zlib
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from math import isfinite, sqrt

IST = timezone(timedelta(hours=5, minutes=30))
CUT = "15:00"
LAST = "15:29"
PIN_ASOF = "09:30"
MIN_DAYS_FOR_VERDICT = 60


def _num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) else None


def load_snapshots(db_path, symbol, minutes=(PIN_ASOF, CUT, LAST)):
    """Return {ist_date: {"HH:MM": payload}} for the wanted IST minutes plus each day's last snapshot."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = con.execute("select minute, payload from chain_snapshots where symbol=? order by minute", (symbol,))
        days = defaultdict(dict)
        last_seen = {}
        for minute, payload in rows:
            stamp = datetime.fromisoformat(minute).astimezone(IST)
            day, hhmm = stamp.date().isoformat(), stamp.strftime("%H:%M")
            if hhmm in minutes:
                days[day][hhmm] = json.loads(zlib.decompress(payload))
            last_seen[day] = (hhmm, payload)
        for day, (hhmm, payload) in last_seen.items():
            days[day]["_last"] = (hhmm, json.loads(zlib.decompress(payload)))
        return dict(days)
    finally:
        con.close()


def total_gex(chain, model):
    """Sum of sign * gamma * OI * S^2 * 0.01 with multiplier 1. Returns (value or None, legs_used, legs_missing)."""
    spot = _num(chain.get("spot"))
    if spot is None:
        return None, 0, 0
    ce_sign, pe_sign = {"calls_positive": (1, -1), "writers_short_both": (-1, -1)}[model]
    total, used, missing = 0.0, 0, 0
    for row in chain.get("rows") or []:
        for side, sign in (("ce", ce_sign), ("pe", pe_sign)):
            gamma = _num((row.get(f"{side}_greeks") or {}).get("gamma"))
            oi = _num(row.get(f"{side}_oi"))
            if gamma is None or oi is None:
                missing += 1
                continue
            total += sign * gamma * oi * spot * spot * 0.01
            used += 1
    return (total if used else None), used, missing


def momentum_days(days):
    """Per-day records; skipped days are returned with a reason."""
    records, skipped = [], []
    ordered = sorted(days)
    for i, day in enumerate(ordered):
        snaps = days[day]
        prev = days[ordered[i - 1]] if i else None
        prev_last = prev.get("_last") if prev else None
        if not prev_last or prev_last[0] < "15:25":
            skipped.append({"day": day, "reason": "NO_PREVIOUS_CLOSE"})
            continue
        if CUT not in snaps or LAST not in snaps:
            skipped.append({"day": day, "reason": "NO_1500_OR_1529"})
            continue
        p0, p1, p2 = (_num(x.get("spot")) for x in (prev_last[1], snaps[CUT], snaps[LAST]))
        if None in (p0, p1, p2) or p0 <= 0 or p1 <= 0:
            skipped.append({"day": day, "reason": "NO_SPOT"})
            continue
        gex_us, _, _ = total_gex(snaps[CUT], "calls_positive")
        gex_in, used, missing = total_gex(snaps[CUT], "writers_short_both")
        records.append({
            "day": day, "prev_day": ordered[i - 1],
            "r_rest": p1 / p0 - 1, "r_last": p2 / p1 - 1,
            "gex_calls_positive": gex_us, "gex_writers_short_both": gex_in,
            "gex_legs_used": used, "gex_legs_missing": missing,
        })
    return records, skipped


def _summary(records):
    pairs = [(r["r_rest"], r["r_last"]) for r in records if r["r_rest"] != 0 and r["r_last"] != 0]
    n = len(pairs)
    if n == 0:
        return {"days": 0}
    same = sum(1 for a, b in pairs if (a > 0) == (b > 0))
    follow = [(1 if a > 0 else -1) * b * 1e4 for a, b in pairs]  # bp earned by following the rest-of-day sign
    up_share = sum(1 for _, b in pairs if b > 0) / n
    out = {
        "days": n,
        "same_direction_share": round(same / n, 3),
        "baseline_best_constant_share": round(max(up_share, 1 - up_share), 3),
        "mean_follow_bp": round(statistics.fmean(follow), 2),
        "median_follow_bp": round(statistics.median(follow), 2),
    }
    if n >= 3:
        sd = statistics.stdev(follow)
        out["t_stat"] = round(statistics.fmean(follow) / (sd / sqrt(n)), 2) if sd > 0 else None
        xs, ys = [a for a, _ in pairs], [b for _, b in pairs]
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        out["slope"] = round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx, 4) if sxx > 0 else None
    return out


def momentum_report(records):
    us_short = [r for r in records if r["gex_calls_positive"] is not None and r["gex_calls_positive"] < 0]
    us_long = [r for r in records if r["gex_calls_positive"] is not None and r["gex_calls_positive"] > 0]
    sized = [r for r in records if r["gex_writers_short_both"] is not None]
    median = statistics.median(abs(r["gex_writers_short_both"]) for r in sized) if sized else None
    big = [r for r in sized if abs(r["gex_writers_short_both"]) >= median] if sized else []
    small = [r for r in sized if abs(r["gex_writers_short_both"]) < median] if sized else []
    n = len(records)
    return {
        "all_days": _summary(records),
        "us_convention_short_gamma": _summary(us_short),
        "us_convention_long_gamma": _summary(us_long),
        "india_default_large_gex": _summary(big),
        "india_default_small_gex": _summary(small),
        "sample_status": "ENOUGH_FOR_VERDICT" if n >= MIN_DAYS_FOR_VERDICT else "TOO_FEW_DAYS",
    }


def _max_oi_strike(chain):
    best, best_oi = None, None
    for row in chain.get("rows") or []:
        strike = _num(row.get("strike"))
        ce, pe = _num(row.get("ce_oi")), _num(row.get("pe_oi"))
        if strike is None or ce is None or pe is None:
            continue
        if best_oi is None or ce + pe > best_oi:
            best, best_oi = strike, ce + pe
    return best


def _strike_step(chain):
    strikes = sorted({_num(r.get("strike")) for r in chain.get("rows") or [] if _num(r.get("strike")) is not None})
    gaps = [b - a for a, b in zip(strikes, strikes[1:]) if b > a]
    return statistics.median(gaps) if gaps else None


def pin_days(days):
    records, skipped = [], []
    for day in sorted(days):
        snaps = days[day]
        if PIN_ASOF not in snaps or LAST not in snaps:
            skipped.append({"day": day, "reason": "NO_0930_OR_1529"})
            continue
        early, close = snaps[PIN_ASOF], snaps[LAST]
        strike, spot, step = _max_oi_strike(early), _num(close.get("spot")), _strike_step(early)
        if strike is None or spot is None or not step:
            skipped.append({"day": day, "reason": "NO_OI_OR_SPOT"})
            continue
        records.append({
            "day": day, "expiry_day": early.get("expiry") == day,
            "max_oi_strike_0930": strike, "close_1529": spot,
            "distance_points": round(abs(spot - strike), 2),
            "distance_in_strike_steps": round(abs(spot - strike) / step, 2),
        })
    return records, skipped


def pin_report(records):
    def part(rows):
        if not rows:
            return {"days": 0}
        steps = [r["distance_in_strike_steps"] for r in rows]
        return {"days": len(rows), "median_steps_from_max_oi": round(statistics.median(steps), 2),
                "within_one_step_share": round(sum(1 for s in steps if s <= 1) / len(rows), 3)}
    expiry = [r for r in records if r["expiry_day"]]
    return {"expiry_days": part(expiry), "other_days": part([r for r in records if not r["expiry_day"]]),
            "sample_status": "TOO_FEW_DAYS" if len(expiry) < 20 else "ENOUGH_FOR_VERDICT"}


def run(db_path, symbols=("NIFTY", "BANKNIFTY", "SENSEX")):
    out = {"source": "recorded chain snapshots (read-only)", "method": __doc__.strip().splitlines()[0], "symbols": {}}
    for symbol in symbols:
        days = load_snapshots(db_path, symbol)
        mom, mom_skipped = momentum_days(days)
        pins, pin_skipped = pin_days(days)
        out["symbols"][symbol] = {
            "momentum": momentum_report(mom), "momentum_days": mom, "momentum_skipped": mom_skipped,
            "pin": pin_report(pins), "pin_days": pins, "pin_skipped": pin_skipped,
        }
    return out


if __name__ == "__main__":
    import sys
    print(json.dumps(run(sys.argv[1]), indent=2))
