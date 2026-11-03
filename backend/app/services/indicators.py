"""Indicators return None until there is sufficient valid history."""
import math


def ema(values: list[float], period: int) -> float | None:
    if period < 1 or len(values) < period or not all(math.isfinite(v) for v in values):
        return None
    result = sum(values[:period]) / period
    alpha = 2 / (period + 1)
    for value in values[period:]:
        result += alpha * (value - result)
    return round(result, 2)


def rsi(values: list[float], period: int = 14) -> float | None:
    if period < 1 or len(values) <= period or not all(math.isfinite(v) for v in values):
        return None
    diffs = [right - left for left, right in zip(values, values[1:])]
    gain = sum(max(diff, 0) for diff in diffs[:period]) / period
    loss = sum(max(-diff, 0) for diff in diffs[:period]) / period
    for diff in diffs[period:]:
        gain = (gain * (period - 1) + max(diff, 0)) / period
        loss = (loss * (period - 1) + max(-diff, 0)) / period
    if gain == 0 and loss == 0:
        return 50.0
    return 100.0 if loss == 0 else round(100 - 100 / (1 + gain / loss), 2)


def vwap(highs, lows, closes, volumes) -> float | None:
    if not closes or not (len(highs) == len(lows) == len(closes) == len(volumes)):
        return None
    if any(v is None or not math.isfinite(v) for seq in (highs, lows, closes, volumes) for v in seq):
        return None
    if any(v < 0 for v in volumes) or sum(volumes) <= 0:
        return None
    return round(sum((h + l + c) / 3 * v for h, l, c, v in zip(highs, lows, closes, volumes)) / sum(volumes), 2)
