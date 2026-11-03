"""Closed-bar setup state reconstructed within the current session."""
from datetime import timedelta
from app.services.market_data import IST

def setup_cards(research, usable):
    if not usable:
        return []
    frame=next((f for f in research.frames if f.minutes==5),None)
    higher=next((f for f in research.frames if f.minutes==15),None)
    if not frame or not frame.history_complete or not frame.as_of or not frame.atr14 or frame.direction in ("STALE","WARMING UP","INCOMPLETE HISTORY"):
        return []
    bars=research.chart_bars.get("5",[])
    day=frame.as_of.astimezone(IST).date()
    from app.services.structure_engine import wilder_ranges
    atr_by_index={i:wilder_ranges(bars[:i+1])[0] for i,bar in enumerate(bars) if bar.time.astimezone(IST).date()==day}
    result=[]
    for level in research.levels:
        if level.kind not in ("support","resistance"):continue
        sign=1 if level.kind=="resistance" else -1
        # Each historical candidate uses only volatility available at that close.
        state="WATCHING"; streak=0; previous=None; trigger=None; changed=None
        confirmed_at=None; retest_at=None; retest="WAITING_BREAKOUT"; tolerance=None
        for i,bar in enumerate(bars):
            close_at=bar.time+timedelta(minutes=5)
            if bar.time.astimezone(IST).date()!=day or bar.time<level.available_at or close_at>frame.as_of:continue
            if previous and bar.time-previous!=timedelta(minutes=5):
                state="WATCHING";streak=0;trigger=None
                confirmed_at=None;retest_at=None;retest="WAITING_BREAKOUT";tolerance=None
            previous=bar.time
            atr=atr_by_index[i]
            if not atr:continue
            threshold=trigger if trigger is not None else level.price+sign*0.15*atr
            outside=sign*(bar.close-threshold)>0
            inside=sign*(bar.close-level.price)<0
            before=state
            if inside:
                if state in ("CONFIRMED","CANDIDATE"):
                    retest="FAILED";retest_at=close_at
                state="INVALIDATED" if state in ("CONFIRMED","CANDIDATE") else state
                streak=0;trigger=None
            elif outside:
                if state!="CONFIRMED":
                    streak+=1
                    trigger=threshold
                    state="CONFIRMED" if streak>=2 else "CANDIDATE"
                    retest="WAITING_BREAKOUT";retest_at=None
                    if state=="CONFIRMED":
                        confirmed_at=close_at;tolerance=abs(threshold-level.price);retest="AWAITING_RETEST"
            elif state!="CONFIRMED":
                streak=0
                if state=="CANDIDATE":state="WATCHING";trigger=None
            # A later completed candle must revisit the frozen breakout band and
            # close beyond the original trigger. The breakout candle is not a retest.
            if state=="CONFIRMED" and confirmed_at and close_at>confirmed_at:
                touches=bar.low<=level.price+tolerance and bar.high>=level.price-tolerance
                if touches and outside and retest!="HELD":
                    retest="HELD";retest_at=close_at
            if state!=before:changed=close_at
        target=next(iter(sorted((l.price for l in research.levels if sign*(l.price-level.price)>0),reverse=sign<0)),None)
        direction="UPTREND" if sign>0 else "DOWNTREND"
        aligned=bool(higher and higher.history_complete and higher.direction==direction)
        evidence=["Two consecutive completed 5m closes beyond the buffered level."] if state=="CONFIRMED" else ["One completed 5m close beyond the buffered level."] if state=="CANDIDATE" else ["A completed 5m close returned through the reference level."] if state=="INVALIDATED" else ["Waiting for a buffered breakout and a second consecutive close."]
        if aligned:evidence.append("15m trend aligns with this direction.")
        concerns=["Price-derived setup; volume/order-flow confirmation unavailable."]
        if not aligned:concerns.append("15m trend is opposing, mixed or unavailable.")
        result.append(dict(id=level.name,title=("Opening-range" if level.name.startswith("Opening-range") else "Previous-day")+" breakout",
            level_name=level.name,direction="UP" if sign>0 else "DOWN",state=state,timeframe="5m",
            trigger=round(trigger if trigger is not None else level.price+sign*.15*frame.atr14,2),
            invalidation=level.price,next_level=target,observed_at=frame.as_of,changed_at=changed,
            evidence=evidence,concerns=concerns,
            retest={"status":retest,"as_of":retest_at,"confirmed_at":confirmed_at,
                    "note":"A later closed 5m candle revisits the frozen breakout band and closes beyond its trigger. A close through the reference invalidates it; gaps reset tracking. Not a prediction."},
            invalidation_rule="A completed 5m close "+("below" if sign>0 else "above")+" the reference level invalidates continuation."))
    return result
