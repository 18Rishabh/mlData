from datetime import datetime
from pydantic import BaseModel


class MarketSnapshot(BaseModel):
    symbol: str = "NIFTY"
    spot: float
    change: float
    change_pct: float
    open: float
    high: float
    low: float
    prev_close: float
    vwap: float
    ema20: float
    rsi14: float
    support: float
    resistance: float
    regime: str
    score: int
    updated_at: datetime


class OptionRow(BaseModel):
    strike: float
    ce_ltp: float
    ce_oi: int
    ce_prev_oi: int
    ce_oi_change: int
    ce_volume: int
    ce_iv: float | None = None
    pe_ltp: float
    pe_oi: int
    pe_prev_oi: int
    pe_oi_change: int
    pe_volume: int
    pe_iv: float | None = None


class OptionChainResponse(BaseModel):
    symbol: str = "NIFTY"
    expiry: str
    spot: float
    pcr: float
    max_call_oi_strike: float
    max_put_oi_strike: float
    rows: list[OptionRow]
