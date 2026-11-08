"""Backtest fill model for Indian index options.

Rule from the build report: buy at ask, sell at bid, using recorded quotes. The mid is shown as
the optimistic reference. Prices are rounded to the NSE tick (0.05), in the direction that
is worse for the trader (buys up, sells down).

Where the spread is unknown, a default half-spread is used, and the result says so. The
multipliers below are design assumptions, not measured. They must be replaced by spreads measured
from the recorder before any result is trusted.

Missing or crossed quotes return None. They are never filled at zero.
"""
from datetime import time
from math import isfinite, floor, ceil

TICK = 0.05
DEFAULT_HALF_SPREAD_PCT = 0.02  # assumption: 2% of mid when no quote spread is available
FAR_OTM_MONEYNESS = 0.10         # |strike/spot - 1| above this is "far OTM"
FAR_OTM_MULT = 2.0               # assumption
OPEN_WINDOW = (time(9, 15), time(9, 30))   # assumption: wide during the first 15 minutes
CLOSE_WINDOW = (time(14, 45), time(15, 30))  # assumption: wide in the last 45 minutes
OPEN_CLOSE_MULT = 1.5            # assumption


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def _nearest_tick(price):
    return round(round(price / TICK) * TICK, 2)


def _round_tick(price, side):
    if side == "BUY":
        return ceil(price / TICK - 1e-9) * TICK
    return floor(price / TICK + 1e-9) * TICK


def spread_multiplier(strike, spot, when_ist: time):
    mult = 1.0
    if spot and abs(strike / spot - 1.0) > FAR_OTM_MONEYNESS:
        mult *= FAR_OTM_MULT
    if OPEN_WINDOW[0] <= when_ist < OPEN_WINDOW[1] or CLOSE_WINDOW[0] <= when_ist < CLOSE_WINDOW[1]:
        mult *= OPEN_CLOSE_MULT
    return mult


def fill_prices(bid, ask, side, strike=None, spot=None, when_ist=None):
    """Return dict with quote fill (report rule), mid (optimistic) and the spread source.

    side: 'BUY' fills at ask, 'SELL' fills at bid. Returns None for missing or crossed quotes.
    """
    if side not in ("BUY", "SELL"):
        return None
    if not (_num(bid) and _num(ask)) or bid <= 0 or ask < bid:
        return None
    mid = (bid + ask) / 2.0
    quote_price = ask if side == "BUY" else bid
    fill = _round_tick(quote_price, side)
    return {"fill": round(fill, 2), "mid": _nearest_tick(mid),
            "quote_spread": round(ask - bid, 4), "spread_source": "quote"}


def synthetic_fill(mid, side, strike, spot, when_ist: time, half_spread_pct=DEFAULT_HALF_SPREAD_PCT):
    """Fill when only a mid is known. Uses the default half-spread, scaled by the multiplier.
    Returns None for invalid input; the result is always labelled as modelled, not quoted."""
    if side not in ("BUY", "SELL") or not _num(mid) or mid <= 0:
        return None
    if not (_num(strike) and _num(spot) and spot > 0 and strike > 0):
        return None
    if not _num(half_spread_pct) or half_spread_pct < 0:
        return None
    mult = spread_multiplier(strike, spot, when_ist)
    half = mid * half_spread_pct * mult
    raw = mid + half if side == "BUY" else mid - half
    if raw <= 0:
        return None
    return {"fill": round(_round_tick(raw, side), 2), "mid": _nearest_tick(mid),
            "quote_spread": None, "spread_source": "modelled", "multiplier": mult}
