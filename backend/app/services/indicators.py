from __future__ import annotations
import numpy as np


def ema(values: list[float], period: int) -> float:
    if not values:
        return 0.0
    alpha = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = alpha * value + (1 - alpha) * result
    return round(float(result), 2)


def rsi(values: list[float], period: int = 14) -> float:
    if len(values) <= period:
        return 50.0
    diff = np.diff(np.asarray(values, dtype=float))
    gains = np.where(diff > 0, diff, 0.0)
    losses = np.where(diff < 0, -diff, 0.0)
    avg_gain = gains[-period:].mean()
    avg_loss = losses[-period:].mean()
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(float(100 - 100 / (1 + rs)), 2)


def vwap(highs: list[float], lows: list[float], closes: list[float], volumes: list[float]) -> float:
    if not closes:
        return 0.0
    tp = (np.asarray(highs) + np.asarray(lows) + np.asarray(closes)) / 3
    vol = np.asarray(volumes, dtype=float)
    if vol.sum() == 0:
        return round(float(closes[-1]), 2)
    return round(float((tp * vol).sum() / vol.sum()), 2)
