"""Explainable price structure. No look-ahead, no institutional-order inference."""
from collections import defaultdict
from datetime import datetime, timedelta, time
from app.models.schemas import Candle, TrendFrame, ReferenceLevel, BreakoutEvent, PriceZone, Scenario, ResearchView
from app.services.indicators import ema, rsi
from app.services.market_data import IST
from app.services.technical_context import daily_pivots, momentum_bands, supertrend, chart_technicals


def aggregate(candles, minutes, now):
    groups = defaultdict(dict)
    for candle in candles:
        stamp = candle.time.astimezone(IST)
        if stamp.second or stamp.microsecond or not time(9,15) <= stamp.time().replace(tzinfo=None) < time(15,30):
            continue
        opening = stamp.replace(hour=9,minute=15,second=0,microsecond=0)
        offset = int((stamp-opening).total_seconds()//60)
        start = opening+timedelta(minutes=(offset//minutes)*minutes)
        if start+timedelta(minutes=minutes) <= now:
            groups[start][stamp] = candle
    result=[]
    for start, by_time in sorted(groups.items()):
        expected=[start+timedelta(minutes=i) for i in range(minutes)]
        if not all(stamp in by_time for stamp in expected):
            continue
        bars=[by_time[stamp] for stamp in expected]
        volume=sum(bar.volume for bar in bars) if all(bar.volume is not None for bar in bars) else None
        result.append(Candle(time=start,open=bars[0].open,high=max(b.high for b in bars),
                             low=min(b.low for b in bars),close=bars[-1].close,volume=volume))
    return result


def wilder_ranges(bars, period=14):
    """ATR and DMI use changes from bar 1. ADX starts after 2*period bars."""
    if len(bars) <= period:
        return None, None, None, None
    tr=[]; plus=[]; minus=[]
    for previous,current in zip(bars,bars[1:]):
        tr.append(max(current.high-current.low,abs(current.high-previous.close),abs(current.low-previous.close)))
        up=current.high-previous.high
        down=previous.low-current.low
        plus.append(up if up>down and up>0 else 0)
        minus.append(down if down>up and down>0 else 0)
    atr=sum(tr[:period])/period
    p=sum(plus[:period])/period; m=sum(minus[:period])/period
    dx=[]
    pdi=mdi=0.0
    for i in range(period-1,len(tr)):
        if i >= period:
            atr=(atr*(period-1)+tr[i])/period
            p=(p*(period-1)+plus[i])/period
            m=(m*(period-1)+minus[i])/period
        pdi=100*p/atr if atr else 0
        mdi=100*m/atr if atr else 0
        dx.append(100*abs(pdi-mdi)/(pdi+mdi) if pdi+mdi else 0)
    adx=None
    if len(dx)>=period:
        adx=sum(dx[:period])/period
        for value in dx[period:]:
            adx=(adx*(period-1)+value)/period
    return round(atr,2), round(adx,2) if adx is not None else None, round(pdi,2), round(mdi,2)


def frame_analysis(bars, minutes, now):
    closes=[bar.close for bar in bars]
    e20,e50=ema(closes,20),ema(closes,50)
    momentum=rsi(closes)
    atr,adx,pdi,mdi=wilder_ranges(bars)
    complete=not any(
        a.time.astimezone(IST).date()==b.time.astimezone(IST).date() and (b.time-a.time).total_seconds()!=minutes*60
        for a,b in zip(bars,bars[1:])
    )
    direction="WARMING UP"
    if bars and e20 is not None and e50 is not None:
        direction="UPTREND" if closes[-1]>e20>e50 else "DOWNTREND" if closes[-1]<e20<e50 else "MIXED"
    if not complete:
        direction="INCOMPLETE HISTORY"
    if bars and (now-(bars[-1].time+timedelta(minutes=minutes))).total_seconds()>minutes*60+120:
        direction="STALE"
    return TrendFrame(minutes=minutes,bars=len(bars),as_of=bars[-1].time+timedelta(minutes=minutes) if bars else None,
        direction=direction,ema20=e20,ema50=e50,rsi14=momentum,atr14=atr,adx14=adx,plus_di=pdi,minus_di=mdi,
        strength="TRENDING" if adx is not None and adx>=25 else "WEAK / RANGE" if adx is not None and adx<20 else "DEVELOPING" if adx is not None else "WARMING UP",
        history_complete=complete, technical={**momentum_bands(closes), **supertrend(bars)} if complete else {})


def reference_levels(inputs, now):
    today=now.astimezone(IST).date()
    opening=datetime.combine(today,time(9,15),IST)
    daily=[bar for bar in inputs.daily_candles if bar.time.astimezone(IST).date()<today]
    levels=[]
    if daily:
        previous=max(daily,key=lambda bar:bar.time)
        for name,price,kind in (("Previous-day high",previous.high,"resistance"),("Previous-day low",previous.low,"support"),("Previous close",previous.close,"reference")):
            levels.append(ReferenceLevel(name=name,price=price,kind=kind,available_at=opening))
    by_time={bar.time:bar for bar in inputs.candles}
    first=[by_time.get(opening+timedelta(minutes=i)) for i in range(15)]
    if opening+timedelta(minutes=15)<=now and all(first):
        for name,price,kind in (("Opening-range high",max(b.high for b in first),"resistance"),("Opening-range low",min(b.low for b in first),"support")):
            levels.append(ReferenceLevel(name=name,price=price,kind=kind,available_at=opening+timedelta(minutes=15)))
    return levels


def breakout_events(bars, levels, atr, now):
    if atr is None or atr<=0:
        return []
    result=[]
    buffer=atr*0.15
    today=now.astimezone(IST).date()
    for level in levels:
        if level.kind not in ("support","resistance"):
            continue
        eligible=[bar for bar in bars if bar.time.astimezone(IST).date()==today and bar.time+timedelta(minutes=5)>level.available_at]
        if not eligible:
            continue
        last=eligible[-1]
        up=level.kind=="resistance"
        outside=lambda bar: bar.close>level.price+buffer if up else bar.close<level.price-buffer
        inside=lambda bar: bar.close<level.price if up else bar.close>level.price
        state=None
        if outside(last):
            state="FOLLOW-THROUGH" if len(eligible)>1 and outside(eligible[-2]) else "BREAKOUT CANDIDATE"
        elif inside(last) and any(outside(bar) for bar in eligible[-4:-1]):
            state="FAILED BREAKOUT"
        elif inside(last) and (last.high>level.price+buffer if up else last.low<level.price-buffer):
            state="WICK REJECTION"
        if state:
            result.append(BreakoutEvent(level=level.name,price=level.price,direction="UP" if up else "DOWN",
                state=state,observed_at=last.time+timedelta(minutes=5),
                explanation=f"Closed 5m bars; {buffer:.2f}-point buffer (0.15 x ATR14). "
                    + ("A close returned inside after a recent buffered breach." if state=="FAILED BREAKOUT" else
                       "Two consecutive closes beyond the buffered level." if state=="FOLLOW-THROUGH" else
                       "Wick crossed the buffer but the candle closed inside." if state=="WICK REJECTION" else
                       "One close beyond the buffer; follow-through is not established.")))
    return result


def price_zones(bars):
    result=[]
    for i in range(14,len(bars)-2):
        pivot=bars[i]; neighbors=bars[i-2:i]+bars[i+1:i+3]
        atr,_,_,_=wilder_ranges(bars[:i+3])
        if not atr or atr<=0:
            continue
        width=atr*0.2
        if all(pivot.low<bar.low for bar in neighbors):
            if not any(bar.close<pivot.low for bar in bars[i+3:]):
                result.append(PriceZone(kind="DEMAND CANDIDATE",low=round(pivot.low,2),high=round(pivot.low+width,2),pivot_at=pivot.time,confirmed_at=bars[i+2].time+timedelta(minutes=5)))
        if all(pivot.high>bar.high for bar in neighbors):
            if not any(bar.close>pivot.high for bar in bars[i+3:]):
                result.append(PriceZone(kind="SUPPLY CANDIDATE",low=round(pivot.high-width,2),high=round(pivot.high,2),pivot_at=pivot.time,confirmed_at=bars[i+2].time+timedelta(minutes=5)))
    return result[-6:]


def option_summary(chain):
    rows=chain.rows
    atm=min(rows,key=lambda row:abs(row.strike-chain.spot))
    summary={"atm_strike":atm.strike,"atm_call_iv":atm.ce_iv,"atm_put_iv":atm.pe_iv,
             "atm_straddle":round(atm.ce_ltp+atm.pe_ltp,2) if atm.ce_ltp is not None and atm.pe_ltp is not None else None,
             "pcr":chain.pcr,"leaders":[]}
    for side in ("ce","pe"):
        complete=all(getattr(row,f"{side}_oi") is not None for row in rows)
        previous_complete=complete and all(getattr(row,f"{side}_prev_oi") is not None for row in rows)
        total=sum(getattr(row,f"{side}_oi") or 0 for row in rows) if complete else None
        previous=sum(getattr(row,f"{side}_prev_oi") or 0 for row in rows) if previous_complete else None
        summary[f"{side}_oi"]=total
        summary[f"{side}_previous_oi"]=previous
        summary[f"{side}_oi_change"]=total-previous if total is not None and previous is not None else None
        valid=[row for row in rows if getattr(row,f"{side}_oi_change") is not None]
        for label,ordered in (("OI increase",sorted(valid,key=lambda r:getattr(r,f"{side}_oi_change"),reverse=True)),
                              ("OI decrease",sorted(valid,key=lambda r:getattr(r,f"{side}_oi_change")))):
            for row in ordered[:2]:
                change=getattr(row,f"{side}_oi_change")
                if (label=="OI increase" and change<=0) or (label=="OI decrease" and change>=0):
                    continue
                old=getattr(row,f"{side}_previous_close")
                price=getattr(row,f"{side}_ltp")
                price_change=round(price-old,2) if price is not None and old is not None and old>0 else None
                summary["leaders"].append({"side":side.upper(),"strike":row.strike,"oi_change":change,
                    "label":label,"premium_change":price_change,
                    "quadrant":f"Price {'up' if price_change>0 else 'down' if price_change<0 else 'flat'} / OI {'up' if change>0 else 'down'}" if price_change is not None else "Premium baseline unavailable"})
    prev_ce=summary["ce_previous_oi"]; prev_pe=summary["pe_previous_oi"]
    summary["previous_pcr"]=round(prev_pe/prev_ce,3) if prev_ce is not None and prev_ce>0 and prev_pe is not None else None
    summary["pcr_change"]=round(chain.pcr-summary["previous_pcr"],3) if chain.pcr is not None and summary["previous_pcr"] is not None else None
    return summary


def broader_analysis(candles, now):
    frames=[]
    for minutes in (30,60):
        bars=aggregate(candles,minutes,now)
        frame=frame_analysis(bars,minutes,now)
        if minutes==60:
            # Ten calendar days cannot reliably warm up 50 hourly bars.
            # Explicitly use a 20-hour trend+slope, without extending broker fetches.
            frame.technical['trend_basis']='close versus EMA20 and EMA20 slope (21 complete bars)'
            if frame.history_complete and frame.direction not in ('STALE','INCOMPLETE HISTORY') and len(bars)>=21:
                previous=ema([b.close for b in bars[:-1]],20)
                frame.direction=('UPTREND' if bars[-1].close>frame.ema20>previous else
                                 'DOWNTREND' if bars[-1].close<frame.ema20<previous else 'MIXED')
        frames.append(frame)
    return frames


def build_research(inputs, now):
    grouped={str(minutes):aggregate(inputs.candles,minutes,now) for minutes in (1,5,15)}
    frames=[frame_analysis(grouped[str(minutes)],minutes,now) for minutes in (1,5,15)]
    chart_emas={}
    for key,bars in grouped.items():
        chart_emas[key]={}
        for period in (20,30,50,200):
            values=[]
            if len(bars)>=period:
                value=sum(b.close for b in bars[:period])/period
                for i in range(period-1,len(bars)):
                    if i>=period:
                        value += (bars[i].close-value)*2/(period+1)
                    if i>=len(bars)-240:
                        values.append({"time":int(bars[i].time.timestamp()),"value":round(value,2)})
            chart_emas[key][str(period)]=values
    levels=reference_levels(inputs,now)
    five=frames[1]
    atr=five.atr14
    events=breakout_events(grouped["5"],levels,atr,now) if five.history_complete and five.direction not in ("STALE","INCOMPLETE HISTORY") else []
    scenarios=[]
    if atr and five.history_complete and five.direction not in ("STALE","WARMING UP"):
        for kind,title in (("resistance","Upside continuation"),("support","Downside continuation")):
            candidates=[level for level in levels if level.kind==kind]
            if candidates:
                level=min(candidates,key=lambda value:abs(value.price-inputs.quote.spot))
                sign=1 if kind=="resistance" else -1
                scenarios.append(Scenario(title=title,
                    condition=f"Two closed 5m candles {'above' if sign==1 else 'below'} {level.price+sign*atr*0.15:.2f} ({level.name} plus volatility buffer); check 15m alignment.",
                    invalidation=f"A closed 5m candle back {'below' if sign==1 else 'above'} {level.price:.2f} weakens this scenario."))
    from app.services.indicator_signals import observations
    from app.services.level_watch import watch_frame
    research = ResearchView(
        level_watch={str(f.minutes): watch_frame(grouped[str(f.minutes)], f.minutes, f, levels, now)
                     for f in frames if f.minutes in (5,15)},
        broader_frames=broader_analysis(inputs.candles,now),
        indicator_signals={key:observations(bars,int(key),now) for key,bars in grouped.items()},
        chart_technicals={str(f.minutes): chart_technicals(grouped[str(f.minutes)], f.history_complete) for f in frames},
        daily_pivots=daily_pivots(inputs.daily_candles, now),
        frames=frames,chart_bars={key:bars[-240:] for key,bars in grouped.items()},chart_emas=chart_emas,levels=levels,breakouts=events,
        zones=price_zones(grouped["5"][-150:]),scenarios=scenarios,option_summary=option_summary(inputs.chain),
        notes=inputs.context_issues+[
            "Scenarios are conditional observations, not predictions or calibrated probabilities.",
            "Demand/supply zones use confirmed price pivots; actual order flow and volume confirmation are unavailable.",
            "Opening range requires all first 15 minutes; breakouts use completed 5m bars and a 0.15 ATR buffer.",
            "Historical bars warm up indicators. Incomplete or stale timeframes are labelled separately.",
            "ATM straddle is a quoted premium sum, not a forecast or target.",
        ],
    )

    # Replay with all available warm-up bars, not the truncated chart window.
    from app.services.setup_watch import setup_cards
    displayed=research.chart_bars
    research.chart_bars=grouped
    research.setups=setup_cards(research,True)
    research.chart_bars=displayed
    return research
