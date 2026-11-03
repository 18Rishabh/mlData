"""Conservative, explainable evidence budget. Scores are not forecast probabilities."""
from datetime import timedelta
from app.services.market_data import IST

VERSION = "market-evidence-v1"
NOTE = "Experimental evidence score, not win probability. 5/10/15m paths are conditions, not timed price forecasts."


def valid(frame, now):
    return bool(frame and frame.history_complete and frame.as_of and
                frame.direction in ("UPTREND", "DOWNTREND", "MIXED") and
                frame.as_of.astimezone(IST).date() == now.astimezone(IST).date() and
                0 <= (now-frame.as_of).total_seconds() <= frame.minutes*60+120)


def assess_market(inputs, research, quality, now):
    result = {"version": VERSION, "status": "UNAVAILABLE", "phase": "WAIT", "direction": "NEUTRAL",
              "score": None, "bullish_score": None, "bearish_score": None, "coverage": 0,
              "confidence": "UNAVAILABLE", "note": NOTE, "as_of": None,
              "supporting": [], "opposing": [], "missing": [], "components": [], "paths": []}
    frames = {f.minutes: f for f in research.frames + research.broader_frames}
    one, five = frames.get(1), frames.get(5)
    if not quality.usable_for_analysis or not valid(one, now) or not valid(five, now):
        result["missing"] = ["Fresh quotes, option receipts and complete closed 1m/5m history are required."]
        return result
    result.update(status="READY", as_of=one.as_of.isoformat(), evaluated_at=now.isoformat())
    components = []
    def add(label, weight, direction, detail, stamp=None):
        components.append({"label": label, "weight": weight, "direction": direction,
                           "detail": detail, "as_of": stamp.isoformat() if stamp else None})
    for minutes, weight in ((5,20),(15,20),(30,15),(60,15)):
        f = frames.get(minutes)
        good = valid(f, now)
        direction = {"UPTREND":"UP", "DOWNTREND":"DOWN"}.get(f.direction, "NEUTRAL") if good else None
        add(f"{minutes}m trend", weight, direction,
            f"{f.direction}; "+f.technical.get('trend_basis','close versus EMA20/50') if good else
            f"Unavailable: needs {21 if minutes==60 else 50} complete bars and a current-session close",
            f.as_of if good else None)
    # RSI, DI and MACD share one budget: correlated indicators are not independent votes.
    hist = five.technical.get("macd_histogram")
    momentum_ready = all(v is not None for v in (five.rsi14, five.plus_di, five.minus_di, hist))
    momentum = None
    if momentum_ready:
        up = five.rsi14 >= 55 and five.plus_di > five.minus_di and hist > 0
        down = five.rsi14 <= 45 and five.minus_di > five.plus_di and hist < 0
        momentum = "UP" if up else "DOWN" if down else "NEUTRAL"
    add("5m momentum",15,momentum,"RSI55/45, DI and MACD must agree; otherwise mixed",five.as_of)
    active = [s for s in research.setups if s.get("state") == "CONFIRMED" and
              s.get("observed_at") == five.as_of]
    directions = {s.get("direction") for s in active}
    structure = next(iter(directions)) if len(directions) == 1 else "NEUTRAL"
    levels = [l for l in research.levels if l.available_at <= now and l.kind in ("support","resistance")]
    add("5m price structure",15,structure if levels else None,
        "Two-close buffered setup confirmation" if active else "No confirmed buffered break of available reference levels",five.as_of)
    bull = sum(c["weight"] for c in components if c["direction"] == "UP")
    bear = sum(c["weight"] for c in components if c["direction"] == "DOWN")
    coverage = sum(c["weight"] for c in components if c["direction"] is not None)
    direction = "UP" if bull-bear >= 25 else "DOWN" if bear-bull >= 25 else "NEUTRAL"
    result.update(components=components, bullish_score=bull, bearish_score=bear,
                  score=bull-bear, coverage=coverage, direction=direction)
    result["missing"] = [c["label"]+": "+c["detail"] for c in components if c["direction"] is None]
    result["supporting"] = [f"{c['label']}: {c['detail']} (+{c['weight']} evidence)" for c in components
                            if direction != "NEUTRAL" and c["direction"] == direction]
    result["opposing"] = [f"{c['label']}: {c['detail']}" for c in components
                          if c["direction"] is not None and (direction == "NEUTRAL" or c["direction"] != direction)]
    close = research.chart_bars["1"][-1].close
    atr = five.atr14
    barriers = [{"label":l.name,"low":l.price,"high":l.price} for l in levels]
    barriers += [{"label":z.kind,"low":z.low,"high":z.high} for z in research.zones if z.confirmed_at <= now]
    support = max((b for b in barriers if b["low"] <= close), key=lambda b:b["low"], default=None)
    resistance = min((b for b in barriers if b["high"] >= close), key=lambda b:b["high"], default=None)
    result.update(reference_price=close, support=support, resistance=resistance)
    caution = []
    weak = five.adx14 is None or five.adx14 < 20
    if weak: caution.append("Weak or unavailable 5m ADX: sideways whipsaws are possible.")
    latest = research.chart_bars["5"][-1]
    extended = bool(atr and atr > 0 and (abs(close-five.ema20) >= 1.5*atr or abs(latest.close-latest.open) >= 1.5*atr))
    if extended: caution.append("Move already extended (1.5 x 5m ATR); wait for a retest instead of chasing.")
    barrier = resistance if direction == "UP" else support if direction == "DOWN" else None
    distance = (max(0,barrier["low"]-close) if direction == "UP" else max(0,close-barrier["high"])) if barrier else None
    blocked = bool(atr and distance is not None and distance <= .5*atr)
    if blocked: caution.append("Nearby opposing level/zone within 0.5 x 5m ATR limits room.")
    higher = [c for c in components if c["label"] in ("15m trend","30m trend","60m trend")]
    conflict = any(c["direction"] not in (None,"NEUTRAL",direction) for c in higher) if direction != "NEUTRAL" else True
    aligned = direction != "NEUTRAL" and all(c["direction"] == direction for c in higher)
    immediate = {"UPTREND":"UP","DOWNTREND":"DOWN"}.get(one.direction)
    immediate_conflict = direction in ("UP", "DOWN") and immediate in ("UP", "DOWN") and immediate != direction
    result["short_term"] = {"direction": immediate or "NEUTRAL", "as_of": one.as_of.isoformat(),
                            "conflicts_with_broader": immediate_conflict}
    if immediate_conflict:
        caution.append("Latest closed 1m trend opposes the broader trend; possible rebound/pullback, not a confirmed reversal.")
    early = direction != "NEUTRAL" and immediate == direction and max(bull,bear) >= 40
    phase = "SIDEWAYS / MIXED" if direction == "NEUTRAL" else "EARLY WATCH" if early else "WAIT"
    five_aligned = {"UPTREND":"UP","DOWNTREND":"DOWN"}.get(five.direction) == direction
    if (aligned and five_aligned and max(bull,bear) >= 70 and min(bull,bear) == 0
            and five.adx14 is not None and five.adx14 >= 25 and early):
        phase = "SUPPORTED"
    if direction != "NEUTRAL" and (extended or blocked): phase = "WAIT / RETEST"
    confidence = "STRONG" if phase == "SUPPORTED" and coverage == 100 else "MODERATE" if phase in ("EARLY WATCH","SUPPORTED") and coverage >= 70 and not conflict and not weak else "LOW"
    result.update(phase=phase, confidence=confidence, caution=caution, extended=extended, blocked=blocked)
    retests = [s for s in active if s.get("direction")==direction and s.get("retest",{}).get("status")=="HELD"]
    quality_label = ("WAIT - mixed direction" if direction=="NEUTRAL" else
                     "WAIT - short-term direction conflicts" if immediate_conflict else
                     "CAUTION - extended or limited room" if extended or blocked else
                     "WAIT - weak or unavailable trend strength" if weak else
                     "CAUTION - higher-timeframe conflict" if conflict else
                     "SUPPORTED - bullish" if phase=="SUPPORTED" and direction=="UP" else
                     "SUPPORTED - bearish" if phase=="SUPPORTED" else
                     "WAIT - short-term confirmation absent" if phase=="WAIT" else "EARLY WATCH - confirmation incomplete")
    result["signal_quality"] = {
        "label":quality_label,
        "tone":"bull" if quality_label=="SUPPORTED - bullish" else "bear" if quality_label=="SUPPORTED - bearish" else "mixed",
        "checks":[
            {"label":"Trend strength", "text":f"5m ADX {five.adx14}: "+("unavailable" if five.adx14 is None else "weak / chop risk" if weak else "strong reference reached" if five.adx14>=25 else "20-25 transition; trend strength uncertain")},
            {"label":"Broader agreement", "text":"15m, 30m and 60m align" if aligned else "Higher timeframes conflict" if conflict and direction!="NEUTRAL" else "Mixed or incomplete higher-timeframe evidence"},
            {"label":"Entry location", "text":"Extended move; avoid chasing" if extended else "Opposing level nearby" if blocked else "Extension/nearby-level checks unavailable" if not atr or not barrier else "No extension or nearby barrier flagged; not an entry instruction"},
            {"label":"Breakout retest", "text":("Held after breakout: "+", ".join(s.get("level_name",s.get("id","reference")) for s in retests)) if retests else "No currently confirmed matching breakout with an observed held retest"}],
        "note":"Quality filters describe current evidence, not accuracy. Retests require later closed candles; waiting can miss moves. Scores and alert thresholds are unchanged."}
    result["indicator_context"] = [
        f"5m RSI {five.rsi14}; ADX {five.adx14}; +DI {five.plus_di}; -DI {five.minus_di}.",
        f"5m MACD histogram {hist}; Supertrend {five.technical.get('supertrend_direction','unavailable')}.",
        f"5m Bollinger lower/upper {five.technical.get('bb_lower','unavailable')} / {five.technical.get('bb_upper','unavailable')}.",
        "Supertrend/Bollinger and crossover details describe the same price history; no extra independent score points."]
    result["opposing"] = caution + result["opposing"]
    chain = inputs.chain
    result["positioning"] = {"expiry":chain.expiry,"pcr":chain.pcr,
        "call_oi_peak":chain.max_call_oi_strike,"put_oi_peak":chain.max_put_oi_strike,
        "call_oi_change":research.option_summary.get("ce_oi_change"),
        "put_oi_change":research.option_summary.get("pe_oi_change"),
        "received_at":chain.received_at.isoformat(),"source_at":chain.source_at.isoformat() if chain.source_at else None,
        "weight":0,"note":"OI versus previous day, not 5m flow. OI does not identify buyers/writers; exchange time unverified when absent. Context only, 0 score points."}
    daily = [b for b in inputs.daily_candles if b.time.astimezone(IST).date() < now.astimezone(IST).date()]
    previous = max(daily,key=lambda b:b.time) if daily else None
    result["daily_context"] = (f"Last returned session {previous.time.astimezone(IST).date()}: "
        + ("above its high" if close > previous.high else "below its low" if close < previous.low else "inside its range")
        + ". Calendar coverage unverified; context only.") if previous else "Completed daily context unavailable."
    result["limitations"] = ["Constituent breadth, futures order flow and independent volume confirmation are unavailable.",
                              "Overlapping index trends and price indicators are correlated; agreement is not independent proof.",
                              "Price-derived zones are candidates, not observed resting orders. No validated outcome probability."]
    if support and resistance and atr and atr > 0:
        low,high = support["low"],resistance["high"]
        result["paths"] = [
            {"minutes":5,"text":f"Watch the next closed 5m bar: above {high:.2f} tests upside; below {low:.2f} tests downside. Inside: range remains possible."},
            {"minutes":10,"text":f"Two consecutive 5m closes beyond the reference plus 0.15 ATR ({(atr or 0)*.15:.2f} points) strengthen a break; return inside weakens it."},
            {"minutes":15,"text":"Next completed 15m close should agree with the break and 30/60m trend. A disagreement keeps the view mixed."}]
        result["invalidation"] = f"Upside view weakens below {low:.2f}; downside view weakens above {high:.2f}, on a closed 5m bar. Index references, not option stops."
    else:
        result["paths"] = [{"minutes":m,"text":"Reference coverage incomplete; no numeric path. Wait for a complete close and review the available trends."} for m in (5,10,15)]
        result["invalidation"] = "A contrary closed 5m trend or loss of fresh data withdraws the view; numeric invalidation unavailable."
    return result
