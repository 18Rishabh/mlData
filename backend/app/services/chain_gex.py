"""Gamma exposure (GEX) per strike and zero-gamma flip, from chain_greeks output.

GEX per leg = sign * gamma * OI * multiplier * S^2 * 0.01
  - gamma: Black-76 gamma from chain_greeks (per 1 point of forward)
  - OI: open interest in contracts from the snapshot
  - multiplier: shares per OI unit (lot size or 1). NOT populated by the provider, so the
    caller must supply it. Without it the output is null with reason NO_MULTIPLIER.
  - S^2 * 0.01: rupees of delta change per 1% move in spot
Sign convention is an explicit choice, because it is uncertain for NSE:
  - "calls_positive" (common US convention): call gamma +, put gamma -
  - "calls_negative": the reverse
  - "writers_short_both": calls and puts both negative (dealers short both legs). This is the
    third option in the build report. The report's flow-signed variant needs OI change between
    snapshots and is not built. This is the DEFAULT (user decision 2026-11-09): Indian retail are
    mostly option buyers, so writers are assumed short both legs. Still an assumption, not validated.
Missing gamma or OI on a leg is treated as unknown: that leg is excluded from totals and counted
in legs_missing, and the output is marked PARTIAL. It is never treated as zero.
The zero-gamma flip re-prices gamma across a spot grid, holding each strike's IV and time fixed,
and interpolates the level where total GEX changes sign. None if no sign change in the grid.
Analytics only; not a trading signal.
"""
from math import isfinite

from app.services.black76 import greeks as b76_greeks
from app.services.chain_greeks import DEFAULT_RATE, chain_greeks

SIGN_MODELS = {"calls_positive": (1, -1), "calls_negative": (-1, 1), "writers_short_both": (-1, -1)}
GRID_STEP = 0.005
GRID_SPAN = 0.08


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def _leg_gex(sign, gamma, oi, multiplier, spot):
    if not (_num(gamma) and _num(oi) and oi >= 0):
        return None
    return sign * gamma * oi * multiplier * spot * spot * 0.01


def gex_profile(chain: dict, now, rate: float = DEFAULT_RATE, multiplier=None,
                sign_model: str = "writers_short_both") -> dict:
    """chain: dict with spot, expiry, rows (strike, ce_bid, ce_ask, pe_bid, pe_ask, ce_oi, pe_oi)."""
    if sign_model not in SIGN_MODELS:
        raise ValueError("unknown sign_model")
    ce_sign, pe_sign = SIGN_MODELS[sign_model]
    base = chain_greeks(chain, now, rate=rate)
    out = {
        "status": "UNAVAILABLE", "reason": None, "sign_model": sign_model,
        "multiplier": multiplier, "rate_assumed": rate, "spot": chain.get("spot"),
        "forward": base.get("forward"), "time_to_expiry_years": base.get("time_to_expiry_years"),
        "total_gex": None, "zero_gamma_flip": None, "legs_missing": 0, "rows": [],
        "note": ("Sign convention and OI units are assumptions; OI multiplier must be supplied. "
                 "Per 1% spot move, rupees. Not a trading signal."),
    }
    if base.get("status") != "READY":
        out["reason"] = base.get("reason") or "NO_GREEKS"
        return out
    if not _num(multiplier) or multiplier <= 0:
        out["reason"] = "NO_MULTIPLIER"
        return out
    spot = chain["spot"]
    oi_by_strike = {r["strike"]: (r.get("ce_oi"), r.get("pe_oi")) for r in chain.get("rows") or []}
    total = 0.0
    legs_missing = 0
    for row in base["rows"]:
        k = row["strike"]
        ce_oi, pe_oi = oi_by_strike.get(k, (None, None))
        ce_gex = _leg_gex(ce_sign, row["ce"]["gamma"], ce_oi, multiplier, spot)
        pe_gex = _leg_gex(pe_sign, row["pe"]["gamma"], pe_oi, multiplier, spot)
        for g in (ce_gex, pe_gex):
            if g is None:
                legs_missing += 1
            else:
                total += g
        net = None if (ce_gex is None or pe_gex is None) else _round(ce_gex + pe_gex)
        out["rows"].append({"strike": k, "ce_gex": _round(ce_gex), "pe_gex": _round(pe_gex), "net_gex": net})
    out["legs_missing"] = legs_missing
    usable = len(base["rows"]) * 2 - legs_missing
    if usable == 0:
        out["reason"] = "NO_GEX_LEGS"
        return out
    out["total_gex"] = _round(total)
    out["status"] = "READY" if legs_missing == 0 else "PARTIAL"
    out["zero_gamma_flip"] = _flip(chain, base, now, rate, multiplier, ce_sign, pe_sign)
    return out


def _round(value):
    return None if value is None else round(value, 2)


def _total_at(base, multiplier, ce_sign, pe_sign, spot_ratio, spot, t, rate):
    fwd = base["forward"] * spot_ratio
    scaled_spot = spot * spot_ratio
    total = 0.0
    for row in base["rows"]:
        k = row["strike"]
        for side, sign, leg in (("CE", ce_sign, row["ce"]), ("PE", pe_sign, row["pe"])):
            iv = leg.get("iv_pct")
            oi = leg.get("oi")
            if iv is None or oi is None:
                continue
            g = b76_greeks(fwd, k, t, rate, iv / 100.0, side)
            if g is None:
                continue
            total += sign * g["gamma"] * oi * multiplier * scaled_spot * scaled_spot * 0.01
    return total


def _flip(chain, base, now, rate, multiplier, ce_sign, pe_sign):
    if base.get("forward") is None or base.get("time_to_expiry_years") in (None, 0):
        return None
    spot = chain["spot"]
    # Attach OI to the greek legs so the sweep can use it.
    oi_by_strike = {r["strike"]: (r.get("ce_oi"), r.get("pe_oi")) for r in chain.get("rows") or []}
    for row in base["rows"]:
        ce_oi, pe_oi = oi_by_strike.get(row["strike"], (None, None))
        row["ce"]["oi"] = ce_oi
        row["pe"]["oi"] = pe_oi
    t = base["time_to_expiry_years"]
    steps = int(round(GRID_SPAN / GRID_STEP))
    points = []
    for i in range(-steps, steps + 1):
        ratio = 1.0 + i * GRID_STEP
        points.append((spot * ratio, _total_at(base, multiplier, ce_sign, pe_sign, ratio, spot, t, rate)))
    best = None
    for i in range(len(points) - 1):
        (s0, g0), (s1, g1) = points[i], points[i + 1]
        if g0 == 0:
            cand = s0
        elif g0 * g1 < 0:
            cand = s0 + (0 - g0) * (s1 - s0) / (g1 - g0)
        else:
            continue
        if best is None or abs(cand - spot) < abs(best - spot):
            best = cand
    return round(best, 2) if best is not None else None
