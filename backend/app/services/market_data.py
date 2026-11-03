"""Broker-independent parsing invariants; UTC storage, Indian session dates."""
import math
from datetime import datetime, timedelta, timezone
from typing import Any
from app.models.schemas import Candle, OptionChainResponse, OptionRow

IST = timezone(timedelta(hours=5, minutes=30))


class ProviderError(RuntimeError):
    def __init__(self, message: str, *, status_code: int = 502, retry_after: float = 3, broker_status: int | None = None, failure_kind: str | None = None, broker_code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.broker_status = broker_status
        self.failure_kind = failure_kind
        self.broker_code = broker_code


def utcnow():
    return datetime.now(timezone.utc)


def number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ProviderError("Broker returned a boolean in a numeric field")
    try:
        result = float(value)
    except (ValueError, TypeError):
        raise ProviderError("Broker returned an invalid numeric field") from None
    if not math.isfinite(result):
        raise ProviderError("Broker returned a non-finite numeric field")
    return result


def count(value: Any) -> int | None:
    result = number(value)
    if result is None:
        return None
    if result < 0 or not result.is_integer():
        raise ProviderError("Broker returned an invalid OI or volume value")
    return int(result)


def timestamp(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            stamp = float(value)
            result = datetime.fromtimestamp(stamp / 1000 if stamp > 1e11 else stamp, timezone.utc)
        else:
            try:
                result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            except ValueError:
                result = datetime.strptime(str(value), "%d/%m/%Y %H:%M:%S")
            if result.tzinfo is None:
                result = result.replace(tzinfo=IST)
        return result.astimezone(timezone.utc) if result.year >= 2000 else None
    except (ValueError, OverflowError, OSError, TypeError):
        return None


def normalize_candles(rows: list[list]) -> list[Candle]:
    by_time: dict[datetime, Candle] = {}
    for row in rows:
        if len(row) < 6:
            raise ProviderError("Broker returned an incomplete candle")
        stamp = timestamp(row[0])
        prices = [number(value) for value in row[1:5]]
        volume = number(row[5])
        if stamp is None or any(value is None or value <= 0 for value in prices):
            raise ProviderError("Broker returned an invalid candle timestamp or price")
        op, high, low, close = prices
        if high < max(op, low, close) or low > min(op, high, close) or (volume is not None and volume < 0):
            raise ProviderError("Broker returned inconsistent OHLC or volume")
        by_time[stamp] = Candle(time=stamp, open=op, high=high, low=low, close=close, volume=volume)
    return [by_time[key] for key in sorted(by_time)]


def build_chain(symbol: str, expiry: str, spot: float | None, rows: list[OptionRow], received_at: datetime):
    if not spot or spot <= 0 or not rows:
        raise ProviderError(f"{symbol}: option chain has no valid underlying price or rows")
    rows = sorted(rows, key=lambda row: row.strike)
    if len({row.strike for row in rows}) != len(rows) or any(row.strike <= 0 for row in rows):
        raise ProviderError("Option chain contains duplicate or invalid strikes")
    complete = all(row.ce_oi is not None and row.pe_oi is not None for row in rows)
    total_ce = sum(row.ce_oi or 0 for row in rows)
    total_pe = sum(row.pe_oi or 0 for row in rows)
    calls = [row for row in rows if row.ce_oi is not None and row.ce_oi > 0]
    puts = [row for row in rows if row.pe_oi is not None and row.pe_oi > 0]
    return OptionChainResponse(
        symbol=symbol, expiry=expiry, spot=spot, rows=rows, received_at=received_at,
        pcr=round(total_pe / total_ce, 3) if complete and total_ce > 0 else None,
        max_call_oi_strike=max(calls, key=lambda row: row.ce_oi).strike if calls else None,
        max_put_oi_strike=max(puts, key=lambda row: row.pe_oi).strike if puts else None,
    )
