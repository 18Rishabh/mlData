from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class Candle(Model):
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class Quote(Model):
    spot: float = Field(gt=0)
    prev_close: float | None = None
    open: float | None = None
    high: float | None = None
    low: float | None = None
    source_at: datetime | None = None
    received_at: datetime


class Greeks(Model):
    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None


class OptionRow(Model):
    strike: float
    ce_lot_size: int | None = Field(default=None, gt=0)
    pe_lot_size: int | None = Field(default=None, gt=0)
    ce_security_id: str | None = None
    ce_bid: float | None = Field(default=None, ge=0)
    ce_ask: float | None = Field(default=None, ge=0)
    ce_bid_quantity: int | None = Field(default=None, ge=0)
    ce_ask_quantity: int | None = Field(default=None, ge=0)
    pe_security_id: str | None = None
    pe_bid: float | None = Field(default=None, ge=0)
    pe_ask: float | None = Field(default=None, ge=0)
    pe_bid_quantity: int | None = Field(default=None, ge=0)
    pe_ask_quantity: int | None = Field(default=None, ge=0)
    ce_ltp: float | None = None
    ce_previous_close: float | None = None
    ce_oi: int | None = None
    ce_prev_oi: int | None = None
    ce_oi_change: int | None = None
    ce_volume: int | None = None
    ce_iv: float | None = None
    ce_greeks: Greeks = Field(default_factory=Greeks)
    pe_ltp: float | None = None
    pe_previous_close: float | None = None
    pe_oi: int | None = None
    pe_prev_oi: int | None = None
    pe_oi_change: int | None = None
    pe_volume: int | None = None
    pe_iv: float | None = None
    pe_greeks: Greeks = Field(default_factory=Greeks)


class OptionChainResponse(Model):
    symbol: str
    expiry: str
    spot: float = Field(gt=0)
    pcr: float | None = None
    max_call_oi_strike: float | None = None
    max_put_oi_strike: float | None = None
    rows: list[OptionRow]
    received_at: datetime
    source_at: datetime | None = None
    oi_change_basis: str = "previous_day"


class MarketInputs(Model):
    quote: Quote
    chain: OptionChainResponse
    candles: list[Candle]
    daily_candles: list[Candle] = Field(default_factory=list)
    context_issues: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    simulated: bool = False


class DataQuality(Model):
    status: Literal["ready", "degraded", "stale", "mock"]
    usable_for_analysis: bool
    quote_source_at: datetime | None
    quote_received_at: datetime
    chain_received_at: datetime
    candle_at: datetime | None
    quote_age_seconds: float | None
    chain_age_seconds: float
    issues: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class MarketSnapshot(Model):
    symbol: str
    spot: float
    change: float | None
    change_pct: float | None
    open: float | None
    high: float | None
    low: float | None
    prev_close: float | None
    vwap: float | None
    ema20: float | None
    rsi14: float | None
    support: float | None
    resistance: float | None
    regime: str
    score: int | None
    score_version: str = "ema-rsi-v1"
    score_components: dict[str, int] = Field(default_factory=dict)
    updated_at: datetime | None


class AlertItem(Model):
    level: str
    title: str
    message: str


class AlertsResponse(Model):
    symbol: str
    items: list[AlertItem]


class TrendFrame(Model):
    technical: dict = Field(default_factory=dict)
    minutes: int
    bars: int
    as_of: datetime | None
    direction: str
    ema20: float | None = None
    ema50: float | None = None
    rsi14: float | None = None
    atr14: float | None = None
    adx14: float | None = None
    plus_di: float | None = None
    minus_di: float | None = None
    strength: str = "WARMING UP"
    history_complete: bool = True


class ReferenceLevel(Model):
    name: str
    price: float
    kind: str
    available_at: datetime


class BreakoutEvent(Model):
    level: str
    price: float
    direction: str
    state: str
    observed_at: datetime
    explanation: str


class PriceZone(Model):
    kind: str
    low: float
    high: float
    pivot_at: datetime
    confirmed_at: datetime
    basis: str = "Confirmed price pivot; not observed resting orders"


class Scenario(Model):
    title: str
    condition: str
    invalidation: str


class ResearchView(Model):
    buying_watch: dict = Field(default_factory=dict)
    options_decision: dict = Field(default_factory=dict)
    level_watch: dict = Field(default_factory=dict)
    market_view: dict = Field(default_factory=dict)
    broader_frames: list[TrendFrame] = Field(default_factory=list)
    indicator_signals: dict = Field(default_factory=dict)
    developing_candles: dict = Field(default_factory=dict)
    chart_technicals: dict = Field(default_factory=dict)
    daily_pivots: dict | None = None
    setups: list[dict] = Field(default_factory=list)
    rule_version: str = "structure-v1"
    live_usable: bool = False
    frames: list[TrendFrame]
    chart_bars: dict[str, list[Candle]]
    chart_emas: dict[str, dict[str, list[dict]]] = Field(default_factory=dict)
    levels: list[ReferenceLevel]
    breakouts: list[BreakoutEvent]
    zones: list[PriceZone]
    scenarios: list[Scenario]
    option_summary: dict
    notes: list[str]


class RollingPoint(Model):
    time: datetime
    strike: float | None = None
    spot: float | None = None
    close: float | None = None
    oi: int | None = None
    iv: float | None = None


class HistoryInputs(Model):
    daily: list[Candle]
    calls: list[RollingPoint] = Field(default_factory=list)
    puts: list[RollingPoint] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class HistoryDay(Model):
    date: str
    status: str
    price: Candle | None = None
    close_change_pct: float | None = None
    call: RollingPoint | None = None
    put: RollingPoint | None = None
    archived_chain: dict | None = None


class HistoryResponse(Model):
    symbol: str
    provider: str
    start_date: str
    end_date: str
    baseline_date: str | None
    baseline_close: float | None
    days: list[HistoryDay]
    issues: list[str]
    notes: list[str]
    archive_comparison: dict = Field(default_factory=dict)


class DashboardResponse(Model):
    schema_version: int = 1
    snapshot_id: str
    provider: str
    generated_at: datetime
    quality: DataQuality
    market: MarketSnapshot
    options: OptionChainResponse
    alerts: AlertsResponse
    research: ResearchView | None = None
