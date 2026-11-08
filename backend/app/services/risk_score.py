"""Separate risk score: required underlying move vs typical move.

This module is deliberately independent of the entry/confluence signal.
It answers one checkable question: how far must the underlying move for an
option buyer to break even after spread, costs and time decay, compared with
how far the underlying typically moves in the holding window?

Missing inputs are never treated as zero. A missing required input returns
status INSUFFICIENT DATA with no score.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# NSE cash session 09:15-15:30 = 375 minutes, 252 trading days.
TRADING_MINUTES_PER_YEAR = 375 * 252
AFTERNOON_MINUTES_SINCE_OPEN = 270  # 13:45 IST


def _pos(value):
    return value is not None and math.isfinite(value) and value > 0


@dataclass(frozen=True)
class RiskInputs:
    premium: float | None = None  # option price per unit (rupees)
    delta: float | None = None  # absolute option delta, 0 < d <= 1
    theta_per_hour: float | None = None  # premium decay per hour, per unit, positive magnitude
    spread: float | None = None  # bid-ask width per unit
    round_trip_cost: float | None = None  # brokerage + taxes per unit
    holding_minutes: float | None = None  # intended holding window
    spot: float | None = None
    iv_pct: float | None = None  # annualised implied volatility in percent
    atr_points: float | None = None  # ATR of one bar, in index points
    bar_minutes: float = 5.0
    iv_percentile: float | None = None  # 0-100
    days_to_expiry: float | None = None
    minutes_since_open: float | None = None
    strike_distance_atr: float | None = None  # strike distance from spot, in ATR units
    event_within_window: bool | None = None
    lot_size: int | None = None
    risk_budget: float | None = None  # rupees per trade


def assess(inp: RiskInputs) -> dict:
    missing: list[str] = []
    if not _pos(inp.premium):
        missing.append("option premium")
    if inp.delta is None or not (0 < inp.delta <= 1):
        missing.append("option delta (0 < |delta| <= 1)")
    if inp.theta_per_hour is None or not math.isfinite(inp.theta_per_hour) or inp.theta_per_hour < 0:
        missing.append("theta per hour (non-negative magnitude)")
    if inp.spread is None or inp.spread < 0:
        missing.append("bid-ask spread")
    if inp.round_trip_cost is None or inp.round_trip_cost < 0:
        missing.append("round-trip cost")
    if not _pos(inp.holding_minutes):
        missing.append("holding window")
    iv_ok = _pos(inp.spot) and _pos(inp.iv_pct)
    atr_ok = _pos(inp.atr_points) and _pos(inp.bar_minutes)
    if not (iv_ok or atr_ok):
        missing.append("typical move source (spot with IV, or ATR)")

    if missing:
        return {
            "status": "INSUFFICIENT DATA",
            "score": None,
            "verdict": "NO TRADE - inputs incomplete",
            "missing": missing,
            "required_move_points": None,
            "typical_move_points": None,
            "ratio": None,
            "penalties": [],
            "lot_flag": None,
            "explanation": "Missing inputs are shown as missing, not treated as zero.",
        }

    holding_hours = inp.holding_minutes / 60.0
    entry_cost = inp.spread / 2.0 + inp.round_trip_cost
    decay_cost = inp.theta_per_hour * holding_hours
    # First-order approximation: ignores gamma and vega. Labelled as such in the output.
    required = (entry_cost + decay_cost) / inp.delta

    typical_iv = None
    if iv_ok:
        typical_iv = inp.spot * inp.iv_pct / 100.0 * math.sqrt(inp.holding_minutes / TRADING_MINUTES_PER_YEAR)
    typical_atr = None
    if atr_ok:
        typical_atr = inp.atr_points * math.sqrt(inp.holding_minutes / inp.bar_minutes)
    typical = typical_iv if typical_iv is not None else typical_atr

    ratio = required / typical if typical > 0 else None
    base = min(70.0, ratio * 50.0)

    penalties: list[tuple[str, float]] = []
    spread_pct = inp.spread / inp.premium * 100.0
    if spread_pct > 10:
        penalties.append(("spread above 10% of premium", 15.0))
    elif spread_pct > 5:
        penalties.append(("spread above 5% of premium", 8.0))
    theta_pct = inp.theta_per_hour / inp.premium * 100.0
    if theta_pct > 10:
        penalties.append(("theta burn above 10% of premium per hour", 10.0))
    if inp.iv_percentile is not None and inp.iv_percentile >= 80:
        penalties.append(("high IV percentile (crush risk)", 8.0))
    if (
        inp.days_to_expiry is not None
        and inp.days_to_expiry <= 0
        and inp.minutes_since_open is not None
        and inp.minutes_since_open >= AFTERNOON_MINUTES_SINCE_OPEN
        and inp.strike_distance_atr is not None
        and inp.strike_distance_atr >= 1.5
    ):
        penalties.append(("expiry-day afternoon far-OTM strike", 10.0))
    if inp.event_within_window:
        penalties.append(("scheduled event inside holding window", 10.0))
    if inp.strike_distance_atr is not None and inp.strike_distance_atr > 2:
        penalties.append(("strike more than 2 ATR away", 10.0))

    score = min(100.0, base + sum(points for _, points in penalties))
    if score >= 70 or (ratio is not None and ratio >= 1.0):
        verdict = "NO TRADE - required move is large against the typical move"
    elif score >= 45:
        verdict = "CAUTION - thin margin between required and typical move"
    else:
        verdict = "NOT BLOCKED BY RISK - this is not a trade signal"

    lot_flag = None
    if _pos(inp.lot_size) and _pos(inp.risk_budget):
        lot_cost = inp.premium * inp.lot_size
        if lot_cost > inp.risk_budget:
            lot_flag = "Minimum lot exceeds risk budget"

    return {
        "status": "OK",
        "score": round(score, 1),
        "verdict": verdict,
        "missing": [],
        "required_move_points": round(required, 2),
        "typical_move_points": round(typical, 2),
        "typical_move_iv_points": None if typical_iv is None else round(typical_iv, 2),
        "typical_move_atr_points": None if typical_atr is None else round(typical_atr, 2),
        "ratio": round(ratio, 3),
        "penalties": [{"reason": reason, "points": points} for reason, points in penalties],
        "lot_flag": lot_flag,
        "explanation": (
            "Required move = (half spread + round-trip cost + theta over the holding window) / |delta|. "
            "First-order: ignores gamma and vega. Typical move = IV-implied move when available, else ATR-scaled."
        ),
    }
