"""Pure assessment of one snapshot; missing/stale evidence never produces a score."""
from datetime import datetime, timedelta
from app.models.schemas import AlertItem, AlertsResponse, DataQuality, MarketInputs, MarketSnapshot
from app.services.indicators import ema, rsi
from app.services.market_data import IST


def analyze(inputs: MarketInputs, now: datetime):
    quote, chain = inputs.quote, inputs.chain
    issues = list(inputs.issues)
    notes = [
        "Index VWAP unavailable: no validated traded-volume instrument is configured.",
        "OI change is against previous-day OI; positive change alone does not establish writing.",
        "Option-chain age measures receipt age; its exchange timestamp is not supplied.",
        "Bias is an experimental rule score, not a probability. EMA/RSI use closed one-minute bars.",
    ]
    quote_age = (now - quote.source_at).total_seconds() if quote.source_at else None
    chain_age = (now - chain.received_at).total_seconds()
    stale = False
    if quote_age is None:
        issues.append("Quote source timestamp is unknown; freshness cannot be verified.")
    elif quote_age < -5:
        issues.append("Quote timestamp is in the future; check clock synchronization.")
    elif quote_age > 15:
        issues.append("Quote is older than 15 seconds.")
        stale = True
    if chain_age > 15:
        issues.append("Option chain is older than 15 seconds.")
        stale = True
    if chain_age < -5:
        issues.append("Option-chain receipt timestamp is in the future.")
    # Exclude unfinished bars and other sessions. Mock remains usable outside market hours.
    candles = [bar for bar in inputs.candles if bar.time + timedelta(minutes=1) <= now
               and (inputs.simulated or bar.time.astimezone(IST).date() == now.astimezone(IST).date())]
    if any(bar.time > now + timedelta(seconds=5) for bar in inputs.candles):
        issues.append("Candle timestamp is in the future.")
    closes = [bar.close for bar in candles]
    e20, r14 = ema(closes, 20), rsi(closes, 14)
    if e20 is None or r14 is None:
        issues.append("At least 20 closed one-minute candles from this session are required.")
    candle_at = candles[-1].time if candles else None
    if candle_at and (now - candle_at).total_seconds() > 180:
        stale = True
        issues.append("Latest closed candle is older than three minutes.")
    if any((b.time - a.time).total_seconds() != 60 for a, b in zip(candles, candles[1:])):
        issues.append("Current-session one-minute history has a gap.")
    if chain.pcr is None:
        issues.append("Complete option OI totals are unavailable.")
    usable = not issues
    components = {}
    if usable:
        components = {
            "price_vs_ema20": 40 if quote.spot > e20 else -40 if quote.spot < e20 else 0,
            "rsi14": 20 if r14 > 55 else -20 if r14 < 45 else 0,
        }
    score = sum(components.values()) if usable else None
    regime = "UNAVAILABLE" if score is None else "BULLISH" if score >= 25 else "BEARISH" if score <= -25 else "NEUTRAL"
    previous = quote.prev_close if quote.prev_close and quote.prev_close > 0 else None
    change = round(quote.spot - previous, 2) if previous else None
    quality = DataQuality(
        status="stale" if stale else "degraded" if not usable else "mock" if inputs.simulated else "ready",
        usable_for_analysis=usable, quote_source_at=quote.source_at, quote_received_at=quote.received_at,
        chain_received_at=chain.received_at, candle_at=candle_at,
        quote_age_seconds=round(max(0, quote_age), 2) if quote_age is not None else None,
        chain_age_seconds=round(max(0, chain_age), 2), issues=list(dict.fromkeys(issues)), notes=notes,
    )
    market = MarketSnapshot(
        symbol=chain.symbol, spot=round(quote.spot, 2), change=change,
        change_pct=round(change / previous * 100, 2) if previous else None,
        open=quote.open, high=quote.high, low=quote.low, prev_close=previous,
        vwap=None, ema20=e20, rsi14=r14,
        support=chain.max_put_oi_strike, resistance=chain.max_call_oi_strike,
        regime=regime, score=score, score_components=components, updated_at=quote.source_at,
    )
    return market, quality


def build_alerts(snapshot: MarketSnapshot, chain, quality: DataQuality):
    if not quality.usable_for_analysis:
        return AlertsResponse(symbol=snapshot.symbol, items=[
            AlertItem(level="warn", title="Assessment withheld", message="Required data is stale, missing, or unverified. See data health."),
        ])
    items = [AlertItem(
        level="info", title=f"{snapshot.regime.title()} rule bias",
        message=f"EMA/RSI rule score {snapshot.score:+d}; components: price versus EMA {snapshot.score_components['price_vs_ema20']:+d}, RSI {snapshot.score_components['rsi14']:+d}.",
    )]
    if chain.pcr is not None:
        items.append(AlertItem(level="info", title="OI ratio", message=f"Put/call OI ratio {chain.pcr:.3f} across the returned expiry."))
    for side, label in (("pe", "Put"), ("ce", "Call")):
        rows = [row for row in chain.rows if getattr(row, f"{side}_oi_change") is not None]
        if rows:
            strongest = max(rows, key=lambda row: getattr(row, f"{side}_oi_change"))
            change = getattr(strongest, f"{side}_oi_change")
            if change > 0:
                items.append(AlertItem(level="info", title=f"{label} OI increase",
                    message=f"Largest increase versus previous-day OI: {change:,} at strike {strongest.strike:.0f}."))
    return AlertsResponse(symbol=snapshot.symbol, items=items)
