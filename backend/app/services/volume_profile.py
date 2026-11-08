"""Volume profile for a session: point of control and value area (roadmap 4.4, the volume part).

Each candle's volume is spread evenly across the price bins its high-low range covers. The
point of control (POC) is the bin with the most volume. The value area is the smallest band
around the POC that holds about 70% of volume, grown one bin at a time toward the side with more
volume (the usual market-profile method).

Candles with missing volume, or with high below low, are excluded and counted. They are never
treated as zero volume. If no candle has usable volume the result is None, which matters for index
data where the feed may not report volume.
"""
from math import isfinite

VALUE_AREA_SHARE = 0.70


def _num(value):
    return type(value) in (int, float) and isfinite(value)


def volume_profile(candles, bins=24):
    if type(bins) is not int or bins < 2 or not candles:
        return None
    usable = []
    excluded = {"NO_VOLUME": 0, "BAD_RANGE": 0}
    for c in candles:
        high, low, volume = c.get("high"), c.get("low"), c.get("volume")
        if not (_num(high) and _num(low)):
            excluded["BAD_RANGE"] += 1
            continue
        if high < low:
            excluded["BAD_RANGE"] += 1
            continue
        if not _num(volume) or volume <= 0:
            excluded["NO_VOLUME"] += 1
            continue
        usable.append((low, high, volume))
    if not usable:
        return None
    lo = min(u[0] for u in usable)
    hi = max(u[1] for u in usable)
    if hi == lo:
        return None
    width = (hi - lo) / bins
    volumes = [0.0] * bins
    for low, high, volume in usable:
        first = min(int((low - lo) / width), bins - 1)
        last = min(int((high - lo) / width), bins - 1)
        if last < first:
            last = first
        share = volume / (last - first + 1)
        for b in range(first, last + 1):
            volumes[b] += share
    total = sum(volumes)
    poc = max(range(bins), key=lambda b: (volumes[b], -b))
    lo_idx = hi_idx = poc
    held = volumes[poc]
    while held < VALUE_AREA_SHARE * total and (lo_idx > 0 or hi_idx < bins - 1):
        below = volumes[lo_idx - 1] if lo_idx > 0 else -1.0
        above = volumes[hi_idx + 1] if hi_idx < bins - 1 else -1.0
        if above >= below:
            hi_idx += 1
            held += volumes[hi_idx]
        else:
            lo_idx -= 1
            held += volumes[lo_idx]
    def price(index):
        return round(lo + (index + 0.5) * width, 2)
    return {
        "poc": price(poc),
        "value_area_high": round(lo + (hi_idx + 1) * width, 2),
        "value_area_low": round(lo + lo_idx * width, 2),
        "value_area_share": round(held / total, 4),
        "bins": bins, "bin_width": round(width, 4),
        "total_volume": round(total, 2),
        "candles_used": len(usable), "excluded": excluded,
    }
