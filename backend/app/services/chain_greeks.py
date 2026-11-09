"""Chain-level Black-76 greeks from a read-only option-chain snapshot.

Pure computation: takes the spot, expiry and per-strike bid/ask already held in an
OptionChainResponse and returns per-strike implied volatility and greeks.

Method
- Mid price per leg = (bid + ask) / 2, only when both sides are present and ask >= bid > 0.
  Last traded prices are not used, because they can be stale.
- Forward from put-call parity: F_k = K + exp(r*T) * (C_mid - P_mid), for strikes where both
  legs have mids and the strike sits within +/- ATM_BAND of spot. The forward is the median of
  those estimates, and at least MIN_PARITY_STRIKES are required. Otherwise no greeks are given.
- Expiry is taken as 15:30 IST on the expiry date (NSE index options settle at the close).
- The risk-free rate is an explicit assumption supplied by the caller and is echoed in the output.

Missing data is reported as None with a reason, never as zero. Output is read-only analytics,
not a trading signal, and carries no order or account information.
"""
from datetime import date, datetime, time, timedelta, timezone
from statistics import median
from math import exp, isfinite

from app.services.black76 import greeks as b76_greeks, implied_vol

IST = timezone(timedelta(hours=5, minutes=30))
ATM_BAND = 0.03
MIN_PARITY_STRIKES = 3
DEFAULT_RATE = 0.065  # assumption: not sourced from a live rate feed


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def mid(bid, ask):
    if not (_num(bid) and _num(ask)) or bid <= 0 or ask < bid:
        return None
    return (bid + ask) / 2.0


def expiry_moment(expiry: str):
    try:
        day = date.fromisoformat(expiry)
    except (TypeError, ValueError):
        return None
    return datetime.combine(day, time(15, 30), tzinfo=IST)


def years_to_expiry(expiry: str, now: datetime):
    moment = expiry_moment(expiry)
    if moment is None or now.tzinfo is None:
        return None
    seconds = (moment - now).total_seconds()
    return seconds / (365.0 * 24 * 3600) if seconds > 0 else 0.0


def chain_dict(chain):
    """Adapt an OptionChainResponse (or any object with spot, expiry, rows) to the plain dict form."""
    rows = []
    for r in chain.rows:
        rows.append({"strike": r.strike, "ce_bid": r.ce_bid, "ce_ask": r.ce_ask,
                     "pe_bid": r.pe_bid, "pe_ask": r.pe_ask,
                     "ce_oi": getattr(r, "ce_oi", None), "pe_oi": getattr(r, "pe_oi", None)})
    return {"spot": chain.spot, "expiry": chain.expiry, "rows": rows}


def _forward(rows, spot, t, rate):
    estimates = []
    discount = exp(rate * t)
    for row in rows:
        if abs(row["strike"] - spot) > ATM_BAND * spot:
            continue
        c = mid(row.get("ce_bid"), row.get("ce_ask"))
        p = mid(row.get("pe_bid"), row.get("pe_ask"))
        if c is None or p is None:
            continue
        estimates.append(row["strike"] + discount * (c - p))
    if len(estimates) < MIN_PARITY_STRIKES:
        return None, len(estimates)
    return median(estimates), len(estimates)


def _leg(side, strike, market_mid, forward, t, rate):
    result = {"mid": market_mid, "iv_pct": None, "delta": None, "gamma": None,
              "vega_per_vol_point": None, "theta_per_day": None, "reason": None}
    if market_mid is None:
        result["reason"] = "NO_QUOTE"
        return result
    if forward is None:
        result["reason"] = "NO_FORWARD"
        return result
    iv = implied_vol(market_mid, forward, strike, t, rate, side)
    if iv is None:
        result["reason"] = "NO_IV"
        return result
    g = b76_greeks(forward, strike, t, rate, iv, side)
    if g is None:
        result["reason"] = "NO_GREEKS"
        return result
    result.update(
        iv_pct=round(iv * 100, 4),
        delta=round(g["delta"], 6),
        gamma=round(g["gamma"], 8),
        vega_per_vol_point=round(g["vega"] / 100.0, 4),
        theta_per_day=round(g["theta"] / 365.0, 4),
        reason=None,
    )
    return result


def chain_greeks(chain: dict, now: datetime, rate: float = DEFAULT_RATE) -> dict:
    """chain: dict with keys spot, expiry ('YYYY-MM-DD') and rows (list of dicts with
    strike, ce_bid, ce_ask, pe_bid, pe_ask). Returns analytics with explicit null reasons."""
    spot = chain.get("spot")
    expiry = chain.get("expiry")
    rows = sorted(chain.get("rows") or [], key=lambda r: r["strike"])
    out = {
        "expiry": expiry, "spot": spot, "rate_assumed": rate, "time_to_expiry_years": None,
        "forward": None, "forward_strikes_used": 0, "status": "UNAVAILABLE", "reason": None,
        "rows": [],
        "note": "Black-76 on mid prices; rate is an assumption; not a trading signal.",
    }
    if not _num(spot) or spot <= 0:
        out["reason"] = "NO_SPOT"
        return out
    t = years_to_expiry(expiry, now)
    if t is None:
        out["reason"] = "BAD_EXPIRY"
        return out
    out["time_to_expiry_years"] = round(t, 6)
    if t <= 0:
        out["reason"] = "EXPIRED"
        return out
    forward, used = _forward(rows, spot, t, rate)
    out["forward"] = round(forward, 2) if forward is not None else None
    out["forward_strikes_used"] = used
    if forward is None:
        out["reason"] = "NO_FORWARD"
    for row in rows:
        k = row["strike"]
        out["rows"].append({
            "strike": k,
            "ce": _leg("CE", k, mid(row.get("ce_bid"), row.get("ce_ask")), forward, t, rate),
            "pe": _leg("PE", k, mid(row.get("pe_bid"), row.get("pe_ask")), forward, t, rate),
        })
    if any(r["ce"]["iv_pct"] is not None or r["pe"]["iv_pct"] is not None for r in out["rows"]):
        out["status"] = "READY"
        out["reason"] = None
    return out
