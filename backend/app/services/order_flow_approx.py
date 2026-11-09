"""Approximate order flow: tick-rule buy and sell volume per bar (roadmap 4.5).

Labelled APPROXIMATE everywhere. Broker ticks are conflated snapshots, not every trade, so the split
is an estimate of who was the aggressor, not a record of it.

Rules, applied to each tick in time order:
- A tick at or above the best ask is a buy. A tick at or below the best bid is a sell.
- Otherwise (inside the spread, or no quote) compare with the previous trade price: an uptick is a
  buy, a downtick is a sell, and an unchanged price keeps the previous classification.
- The first tick with no quote and no previous price cannot be classified. It is counted as
  UNCLASSIFIED, never as buy or sell.

Input: ticks as dicts {"time": aware datetime, "price": float, "volume": traded since the previous
tick (not cumulative day volume; the caller must difference cumulative volume), "bid": float|None,
"ask": float|None}. Ticks with missing or negative volume are excluded and counted, not treated as zero.

Depth is not used. The recorder does not store depth, so depth-based footprints are not built here.
Returns None when there are no usable ticks.
"""
from datetime import timedelta, timezone
from math import isfinite

IST = timezone(timedelta(hours=5, minutes=30))
LABEL = "APPROXIMATE"


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def _bar_start(ts, bar_minutes):
    local = ts.astimezone(IST)
    minute = (local.hour * 60 + local.minute) // bar_minutes * bar_minutes
    return local.replace(hour=minute // 60, minute=minute % 60, second=0, microsecond=0).isoformat()


def _classify(price, bid, ask, prev_price, prev_side):
    if _num(ask) and price >= ask:
        return "BUY"
    if _num(bid) and price <= bid:
        return "SELL"
    if prev_price is None:
        return None
    if price > prev_price:
        return "BUY"
    if price < prev_price:
        return "SELL"
    return prev_side


def tick_rule_bars(ticks, bar_minutes=1):
    if type(bar_minutes) is not int or bar_minutes < 1 or not ticks:
        return None
    excluded = {"NO_VOLUME": 0, "NO_PRICE": 0}
    bars = {}
    prev_price = None
    prev_side = None
    used = 0
    unclassified = 0
    for tick in ticks:
        ts, price, volume = tick.get("time"), tick.get("price"), tick.get("volume")
        if getattr(ts, "tzinfo", None) is None:
            excluded["NO_PRICE"] += 1
            continue
        if not _num(price) or price <= 0:
            excluded["NO_PRICE"] += 1
            continue
        if not _num(volume) or volume < 0:
            excluded["NO_VOLUME"] += 1
            continue
        side = _classify(price, tick.get("bid"), tick.get("ask"), prev_price, prev_side)
        bar = bars.setdefault(_bar_start(ts, bar_minutes), {"buy": 0, "sell": 0, "unclassified": 0})
        if side is None:
            bar["unclassified"] += volume
            unclassified += volume
        else:
            bar["buy" if side == "BUY" else "sell"] += volume
            used += volume
        prev_price, prev_side = price, side
    if not bars:
        return None
    out = []
    for start in sorted(bars):
        b = bars[start]
        out.append({"bar_start_ist": start, "buy_volume": b["buy"], "sell_volume": b["sell"],
                    "delta": b["buy"] - b["sell"], "unclassified_volume": b["unclassified"]})
    return {"label": LABEL, "bar_minutes": bar_minutes, "bars": out,
            "classified_volume": used, "unclassified_volume": unclassified, "excluded": excluded}
