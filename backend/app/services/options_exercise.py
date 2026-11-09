"""Exercise policy for held-to-expiry index options: square off before the close, or let
in-the-money options exercise.

Rules from the build report:
- Squaring off costs the sell-leg charges (brokerage, exchange, GST, SEBI, STT on the sale).
- Letting an in-the-money option exercise costs exercise STT on intrinsic value and a brokerage charge.
  Settlement charges for exercise are NOT modelled here (the report does not give them), so the
  exercise cost is a lower bound and is labelled that way.
- An out-of-the-money option expires worthless: there is no exercise charge and no sale.

All amounts are rupees. Missing or invalid inputs return None, never zero.
"""
from datetime import date
from math import isfinite

from app.services.options_costs import DEFAULT_BROKERAGE, GST_RATE, exercise_stt, leg_cost


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def square_off_net(premium, quantity, when: date, exchange="NSE"):
    """Net proceeds from selling the position before the close. None if invalid."""
    leg = leg_cost(premium, quantity, "SELL", when, exchange)
    if leg is None:
        return None
    return round(premium * quantity - leg["total"], 2)


def exercise_net(intrinsic_per_unit, quantity, when: date, brokerage=DEFAULT_BROKERAGE):
    """Net cash from exercising an in-the-money option, before settlement charges (not modelled).
    Returns None if invalid. Out-of-the-money (intrinsic 0) gives 0 with no charges."""
    if not _num(intrinsic_per_unit) or not _num(quantity) or intrinsic_per_unit < 0 or quantity <= 0:
        return None
    if not _num(brokerage) or brokerage < 0:
        return None
    if intrinsic_per_unit == 0:
        return {"gross": 0.0, "stt": 0.0, "brokerage": 0.0, "gst": 0.0, "net": 0.0,
                "settlement_charges_modelled": False}
    stt = exercise_stt(intrinsic_per_unit, quantity, when)
    if stt is None:
        return None
    gst = GST_RATE * brokerage
    gross = intrinsic_per_unit * quantity
    net = gross - stt - brokerage - gst
    return {"gross": round(gross, 2), "stt": round(stt, 2), "brokerage": round(brokerage, 2),
            "gst": round(gst, 2), "net": round(net, 2), "settlement_charges_modelled": False}


def compare_policies(intrinsic_per_unit, premium_at_close, quantity, when: date, exchange="NSE"):
    """Compare squaring off at the close with letting the position exercise.

    premium_at_close is the option's price at the last trade before the close. Returns the better
    policy and both numbers, or None if inputs are invalid. The exercise figure excludes settlement
    charges, so a close call should be checked against the exchange schedule."""
    sq = square_off_net(premium_at_close, quantity, when, exchange)
    ex = exercise_net(intrinsic_per_unit, quantity, when)
    if sq is None or ex is None:
        return None
    best = "SQUARE_OFF" if sq >= ex["net"] else "EXERCISE"
    return {"square_off_net": sq, "exercise_net": ex["net"], "better": best,
            "exercise_detail": ex, "exercise_is_lower_bound": True}
