"""Round-trip cost model for Indian index options (backtest use).

Rates follow the build report's cost table. They are dated where the report dates them, and
they are NOT yet checked against the broker or exchange schedules. Every amount is in rupees.

Per executed leg (premium turnover = premium * quantity):
- brokerage: flat per order (default 20)
- exchange transaction charge: NSE 0.03553%, BSE 0.0325% of turnover
- SEBI fee: 10 rupees per crore (0.0001%) of turnover
- GST 18% on brokerage + exchange charge + SEBI fee
- stamp duty 0.003% on buys only
- STT on sell premium: 0.10% before 1 Apr 2026, 0.15% from that date
- STT on exercise: 0.13% before 1 Apr 2026, 0.15% from that date, on intrinsic value

Missing or invalid inputs return None. They are never treated as zero.
"""
from datetime import date

STT_CHANGE = date(2026, 4, 1)
EXCHANGE_RATE = {"NSE": 0.0003553, "BSE": 0.000325}
SEBI_RATE = 0.0000010  # 10 rupees per crore
GST_RATE = 0.18
STAMP_BUY_RATE = 0.00003
DEFAULT_BROKERAGE = 20.0


def _num(value):
    return type(value) in (int, float) and value == value and value not in (float("inf"), float("-inf"))


def stt_sell_rate(when: date):
    if type(when) is not date:
        return None
    return 0.0015 if when >= STT_CHANGE else 0.0010


def stt_exercise_rate(when: date):
    if type(when) is not date:
        return None
    return 0.0015 if when >= STT_CHANGE else 0.0013


def leg_cost(premium, quantity, side, when: date, exchange="NSE", brokerage=DEFAULT_BROKERAGE):
    """Cost of one executed leg. side is 'BUY' or 'SELL'. Returns dict or None."""
    if side not in ("BUY", "SELL") or exchange not in EXCHANGE_RATE:
        return None
    if not (_num(premium) and _num(quantity) and _num(brokerage)) or premium <= 0 or quantity <= 0 or brokerage < 0:
        return None
    rate_stt = stt_sell_rate(when)
    if rate_stt is None:
        return None
    turnover = premium * quantity
    exchange_charge = EXCHANGE_RATE[exchange] * turnover
    sebi = SEBI_RATE * turnover
    gst = GST_RATE * (brokerage + exchange_charge + sebi)
    stamp = STAMP_BUY_RATE * turnover if side == "BUY" else 0.0
    stt = rate_stt * turnover if side == "SELL" else 0.0
    total = brokerage + exchange_charge + sebi + gst + stamp + stt
    return {"turnover": round(turnover, 2), "brokerage": round(brokerage, 2),
            "exchange": round(exchange_charge, 4), "sebi": round(sebi, 4), "gst": round(gst, 4),
            "stamp": round(stamp, 4), "stt": round(stt, 4), "total": round(total, 4)}


def round_trip_cost(entry_premium, exit_premium, quantity, entry_date: date, exit_date: date,
                    exchange="NSE", brokerage=DEFAULT_BROKERAGE):
    """Buy at entry and sell at exit. Returns total rupees or None."""
    buy = leg_cost(entry_premium, quantity, "BUY", entry_date, exchange, brokerage)
    sell = leg_cost(exit_premium, quantity, "SELL", exit_date, exchange, brokerage)
    if buy is None or sell is None:
        return None
    return round(buy["total"] + sell["total"], 4)


def exercise_stt(intrinsic_per_unit, quantity, when: date):
    """STT charged on exercise of an in-the-money option, on intrinsic value. None if invalid."""
    rate = stt_exercise_rate(when)
    if rate is None or not _num(intrinsic_per_unit) or not _num(quantity):
        return None
    if intrinsic_per_unit < 0 or quantity <= 0:
        return None
    return round(rate * intrinsic_per_unit * quantity, 4)
