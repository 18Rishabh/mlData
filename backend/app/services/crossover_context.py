"""Experimental closed-bar crossover evidence; no calibrated success claims."""
from datetime import timedelta
from app.services.indicators import ema


def average_series(closes,period,kind='EMA'):
    values=[None]*len(closes)
    if len(closes)<period:return values
    value=sum(closes[:period])/period
    for i in range(period-1,len(closes)):
        if kind=='SMA':value=sum(closes[i-period+1:i+1])/period
        elif i>=period:value+=(closes[i]-value)*2/(period+1)
        values[i]=value
    return values


def assess_cross(bars,minutes,frame,fast_period=20,slow_period=30,fast_kind='EMA',slow_kind='EMA'):
    closes=[b.close for b in bars]
    fast=average_series(closes,fast_period,fast_kind);slow=average_series(closes,slow_period,slow_kind)
    name=f'{fast_kind}{fast_period}/{slow_kind}{slow_period}'
    if not bars or fast[-1] is None or slow[-1] is None or not frame.history_complete:
        return {'pair':name,'verdict':'INSUFFICIENT EVIDENCE','support':[],'concerns':['Complete warm-up history required.']}
    direction='UP' if fast[-1]>slow[-1] else 'DOWN' if fast[-1]<slow[-1] else 'NEUTRAL'
    sign=1 if direction=='UP' else -1
    last=bars[-1];span=last.high-last.low
    support=[];concerns=[];missing=[]
    strong=bool(span>0 and sign*(last.close-last.open)>0 and abs(last.close-last.open)/span>=.5 and
        ((last.close-last.low)/span>=.75 if sign==1 else (last.high-last.close)/span>=.75) and
        (last.close>max(fast[-1],slow[-1]) if sign==1 else last.close<min(fast[-1],slow[-1])))
    (support if strong else concerns).append('Strong directional close beyond both averages.' if strong else 'Candle lacks a strong directional close beyond both averages.')
    momentum=frame.rsi14 is not None and sign*(frame.rsi14-50)>0
    (support if momentum else concerns).append(f'RSI14 {frame.rsi14:.2f} '+('supports direction.' if momentum else 'does not support direction.') if frame.rsi14 is not None else 'RSI unavailable.')
    for period in (50,200):
        values=average_series(closes,period)
        if len(values)<2 or values[-2] is None:
            missing.append(f'EMA{period} slope needs {period+1} completed bars.')
        else:
            agrees=sign*(last.close-values[-1])>0 and sign*(values[-1]-values[-2])>0
            (support if agrees else concerns).append(f'EMA{period} {values[-1]:.2f}: '+('price and slope agree.' if agrees else 'price or slope conflicts.'))
    atr=frame.atr14
    distance=abs(fast[-1]-slow[-1])/atr if atr is not None and atr>0 else None
    if distance is None:missing.append('Positive ATR14 required to judge average separation.')
    elif distance<.1:concerns.append(f'Averages are close: {distance:.2f} ATR apart (below 0.10).')
    else:support.append(f'Average separation {distance:.2f} ATR (at least 0.10).')
    if frame.adx14 is None:missing.append('ADX14 unavailable.')
    elif frame.adx14<20:concerns.append(f'ADX14 {frame.adx14:.2f}: weak trend / sideways risk.')
    else:support.append(f'ADX14 {frame.adx14:.2f}: above weak-trend threshold 20.')
    # Count actual completed adjacent-bar crosses, never bridge sessions or gaps.
    crossings=[]
    for i in range(max(1,len(bars)-10),len(bars)):
        if fast[i-1] is None or slow[i-1] is None or bars[i].time-bars[i-1].time!=timedelta(minutes=minutes):continue
        old=fast[i-1]-slow[i-1];new=fast[i]-slow[i]
        if old<=0<new or old>=0>new:crossings.append(i)
    recent_crosses=len(crossings)
    if recent_crosses>=2:concerns.append(f'{recent_crosses} crosses in the last 10 bars: repeated-cross whipsaw risk.')
    if direction=='NEUTRAL':concerns.append('The two averages are equal; no directional crossover.')
    # Newly formed crosses remain provisional until a subsequent closed candle.
    newest=crossings[-1] if crossings else None
    held=bool(newest is not None and newest<len(bars)-1 and
        all(b.time-a.time==timedelta(minutes=minutes) for a,b in zip(bars[newest:],bars[newest+1:])) and
        all(sign*(fast[i]-slow[i])>0 and (closes[i]>max(fast[i],slow[i]) if sign==1 else closes[i]<min(fast[i],slow[i])) for i in range(newest,len(bars))))
    if newest==len(bars)-1:concerns.append('New cross: a later completed candle has not confirmed follow-through.')
    high_risk=recent_crosses>=2 or (frame.adx14 is not None and frame.adx14<20) or (distance is not None and distance<.1)
    verdict='HIGH WHIPSAW RISK' if high_risk else 'INSUFFICIENT EVIDENCE' if missing else 'MIXED / WAIT' if concerns else 'SUPPORTING EVIDENCE'
    pivot=None;attr='low' if sign==1 else 'high'
    for i in range(max(2,len(bars)-80),len(bars)-2):
        window=bars[i-2:i+3];value=getattr(bars[i],attr)
        if any(b.time-a.time!=timedelta(minutes=minutes) for a,b in zip(window,window[1:])):continue
        if sign*(last.close-value)>0 and all(value<getattr(b,attr) if sign==1 else value>getattr(b,attr) for b in window if b is not bars[i]):pivot=value
    volumes=[b.volume for b in bars[-21:-1]]
    baseline=sum(volumes)/20 if len(volumes)==20 and all(v is not None and v>=0 for v in volumes) else None
    ratio=last.volume/baseline if baseline and last.volume is not None and last.volume>=0 else None
    volume_context=(f'Volume {ratio:.2f}x prior 20-bar average; '+('expanded (at least 1.5x).' if ratio>=1.5 else 'no 1.5x expansion.') if ratio is not None else 'Volume confirmation unavailable; no volume is inferred for spot indices.')
    if direction=='NEUTRAL':verdict='MIXED / WAIT'
    reference=f'{slow_kind}{slow_period} {slow[-1]:.2f}; confirmed swing {attr} '+(f'{pivot:.2f}.' if pivot is not None else 'unavailable.')
    invalidation=f'A completed close back {"below" if sign==1 else "above"} the slow average weakens this direction. '+reference
    if direction=='NEUTRAL':invalidation='Averages are equal; no directional invalidation is established. '+reference
    next_check='Wait for a later strong close holding beyond both averages, RSI/trend agreement and lower whipsaw risk.'
    if verdict=='SUPPORTING EVIDENCE':next_check='Evidence agrees now; monitor for a close back through the slow average or a reverse cross. This is not a validated entry.'
    text=f'{name}: {verdict}. '+ ' '.join(support+concerns+missing)+ ' '+invalidation+' '+next_check+' Reference levels are not executable stops; index levels are not option-premium stops.'
    return dict(pair=name,direction=direction,verdict=verdict,support=support,concerns=concerns,missing=missing,
        separation_atr=round(distance,4) if distance is not None else None,recent_crosses=recent_crosses,
        follow_through=held,cross_age_bars=len(bars)-1-newest if newest is not None else None,slow_reference=round(slow[-1],2),swing_reference=pivot,
        invalidation=invalidation,next_check=next_check,text=text,volume_context=volume_context,
        note='Experimental rules, not measured win probability. References are not executable stops; index points are not option-premium stops.')
