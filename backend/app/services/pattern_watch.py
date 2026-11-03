"""Named closed-bar patterns. Experimental rules, never reversal probabilities."""
from datetime import timedelta
from math import isfinite
from app.services.market_data import IST
from app.services.technical_context import oscillator_series, momentum_bands


def pattern_history(bars, minutes, now, complete=True):
    if minutes not in (5, 15) or not complete:
        return []
    bars = [b for b in bars if b.time + timedelta(minutes=minutes) <= now]
    if len(bars) < 51:
        return []
    series = oscillator_series(bars)
    values = {key: {p['time']: p['value'] for p in points} for key, points in series.items()}
    points = []
    for i, bar in enumerate(bars):
        t = int(bar.time.timestamp())
        if i < 19 or t not in values['rsi']:
            continue
        bands = momentum_bands([b.close for b in bars[i-19:i+1]])
        points.append({'bar':bar, **{key: data.get(t) for key,data in values.items()}, **bands})
    return detect_patterns(points, minutes)


def detect_patterns(points, minutes):
    """Input values are contemporaneous. Reset episodes at gaps/session boundaries."""
    events=[]; seed=None; previous=None
    for index, p in enumerate(points):
        b=p['bar']; rsi=p.get('rsi'); lower=p.get('bb_lower'); upper=p.get('bb_upper')
        if not all(type(v) in (int,float) and isfinite(v) for v in (rsi,lower,upper)) or not 0<=rsi<=100 or lower>upper:
            seed=None;previous=None;continue
        adjacent=previous is not None and b.time-previous['bar'].time==timedelta(minutes=minutes) and b.time.astimezone(IST).date()==previous['bar'].time.astimezone(IST).date()
        if not adjacent: seed=None
        low=rsi<24 and b.close<lower
        high=rsi>76 and b.close>upper
        def add(key,stage,title,direction,description,next_check,invalidation=None):
            caution=['Experimental pattern; no validated win rate. Indicators reuse the same price history.']
            adx=p.get('adx')
            if adx is not None and adx>=25:
                caution.append('ADX is at least 25: strong trends can keep moving outside the bands; countertrend recovery may fail.')
            else:
                caution.append('Trend strength is weak or unavailable; repeated false moves are possible.')
            stamp=b.time+timedelta(minutes=minutes)
            events.append(dict(key=key,category='PATTERN WATCH',stage=stage,title=title,direction=direction,
                minutes=minutes,time=int(b.time.timestamp()),observed_at=stamp.isoformat(),
                message=description,next_check=next_check,invalidation=invalidation,
                evidence=[f'Closed price {b.close:.2f}; RSI14 {rsi:.2f}.',f'Bollinger 20/2 lower {lower:.2f}, upper {upper:.2f}.'],
                cautions=caution))
        if adjacent:
            prior=previous['bar']; pr=previous['rsi']
            old_low=pr<24 and prior.close<previous['bb_lower']
            old_high=pr>76 and prior.close>previous['bb_upper']
            recovered=False
            if seed and index-seed['index']<=3:
                side=seed['side']; inside=lower<b.close<upper
                if inside and (rsi>30 and b.close>prior.high if side=='LOW' else rsi<70 and b.close<prior.low):
                    level=seed['bar'].low if side=='LOW' else seed['bar'].high
                    rule=f'A later closed {minutes}m candle '+('below' if side=='LOW' else 'above')+f' {level:.2f} invalidates this recovery observation.'
                    add('BB_RSI_RECOVERY_'+side,'RECOVERY','Lower-band recovery' if side=='LOW' else 'Upper-band cooling',
                        'UP' if side=='LOW' else 'DOWN',
                        f'Within three candles of the stretch, price closed inside the bands, RSI returned '+('above 30 and price cleared the prior high.' if side=='LOW' else 'below 70 and price broke the prior low.'),
                        'Check whether later closes hold the recovery and whether 15m context agrees. A trend reversal is not established.',rule)
                    seed=None; recovered=True
            if seed and index-seed['index']>3: seed=None
            if (low and not old_low) or (high and not old_high):
                side='LOW' if low else 'HIGH';seed={'side':side,'index':index,'bar':b}
                add('BB_RSI_STRETCH_'+side,'STRETCH','RSI + lower-band stretch' if low else 'RSI + upper-band stretch','NEUTRAL',
                    'RSI14 below 24 and close below the lower band.' if low else 'RSI14 above 76 and close above the upper band.',
                    'Within the next three closed candles, watch for a close inside the bands, RSI '+('above 30 and price above the prior high.' if low else 'below 70 and price below the prior low.')+' Otherwise the recovery watch expires. This is not a reversal signal.')
            if not recovered and (pr<=30<rsi or pr>=70>rsi):
                up=pr<=30<rsi
                add('RSI_RECOVERY_LOW' if up else 'RSI_RECOVERY_HIGH','MOMENTUM','RSI leaves oversold' if up else 'RSI leaves overbought','UP' if up else 'DOWN',
                    f'RSI14 moved from {pr:.2f} to {rsi:.2f}; it left the '+('oversold' if up else 'overbought')+' reference zone.',
                    'Check the next closed candle and broader trend. RSI alone does not confirm a reversal.')
            data=[p.get(k) for k in ('macd','macd_signal','plus_di','minus_di','adx')]+[previous.get(k) for k in ('macd','macd_signal')]
            if all(type(v) in (int,float) and isfinite(v) for v in data):
                m,s,di,minus,adx,old_m,old_s=data
                up=old_m<=old_s and m>s and di>minus
                down=old_m>=old_s and m<s and minus>di
                if adx>=25 and (up or down):
                    add('MACD_ADX','ALIGNMENT','MACD + DI / ADX alignment','UP' if up else 'DOWN',
                        f'MACD crossed its signal, directional movement agrees and ADX14 is {adx:.2f} (at least 25).',
                        'Watch for the cross to hold; an opposite MACD cross or DI disagreement removes this alignment. ADX measures strength, not direction.')
        previous=p
    return events
