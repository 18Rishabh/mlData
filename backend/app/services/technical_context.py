"""Display-only daily pivots, isolated from alert reference levels."""
from math import isfinite
from app.services.market_data import IST


def supertrend(bars, period=10, multiplier=3, series=False):
    """Wilder ATR seeded from first period TRs (first TR = high-low).

    Initial state is down; strict close crossings switch the trailing band.
    Caller rejects incomplete history and supplies completed candles only.
    """
    if period < 1 or multiplier <= 0 or len(bars) < period:
        return [] if series else {}
    if any(not all(isfinite(v) and v > 0 for v in (b.high, b.low, b.close))
           or not b.low <= b.close <= b.high for b in bars):
        return [] if series else {}
    ranges = [bars[0].high-bars[0].low]
    ranges.extend(max(b.high-b.low, abs(b.high-a.close), abs(b.low-a.close))
                  for a, b in zip(bars, bars[1:]))
    atr = sum(ranges[:period])/period
    upper = lower = None
    up = False
    points = []
    for i in range(period-1, len(bars)):
        if i >= period:
            atr = (atr*(period-1)+ranges[i])/period
        midpoint = (bars[i].high+bars[i].low)/2
        basic_upper, basic_lower = midpoint+multiplier*atr, midpoint-multiplier*atr
        if upper is None:
            upper, lower = basic_upper, basic_lower
        else:
            upper = basic_upper if basic_upper < upper or bars[i-1].close > upper else upper
            lower = basic_lower if basic_lower > lower or bars[i-1].close < lower else lower
            up = bars[i].close >= lower if up else bars[i].close > upper
        if series:
            points.append({'time': int(bars[i].time.timestamp()),
                           'value': round(lower if up else upper, 4)})
    if series:
        return points
    return {'supertrend': round(lower if up else upper, 4),
            'supertrend_direction': 'UP' if up else 'DOWN'}


def chart_technicals(bars, complete):
    if not complete:
        return {}
    result = {'supertrend': supertrend(bars, series=True)[-240:]}
    for key in ('bb_upper', 'bb_middle', 'bb_lower'):
        result[key] = []
    for i in range(max(19, len(bars)-240), len(bars)):
        values = momentum_bands([b.close for b in bars[i-19:i+1]])
        for key in ('bb_upper', 'bb_middle', 'bb_lower'):
            if key in values:
                result[key].append({'time': int(bars[i].time.timestamp()), 'value': values[key]})
    result.update(oscillator_series(bars))
    return result


def oscillator_series(bars):
    """Single pass, same Wilder/SMA seeds as scalar calculations; last 120 points."""
    keys=('rsi','adx','plus_di','minus_di','macd','macd_signal','sma22','sma33','sma50')
    result={k:[] for k in keys}
    closes=[]; differences=[]; dx=[]
    fast=slow=signal=None
    gain=loss=atr=plus=minus=0.0
    for i,b in enumerate(bars):
        closes.append(b.close); values={}
        if i==11:fast=sum(closes)/12
        elif i>11:fast+=(b.close-fast)*2/13
        if i==25:slow=sum(closes)/26
        elif i>25:slow+=(b.close-slow)*2/27
        if i>=25:
            difference=fast-slow;differences.append(difference)
            values['macd']=round(difference,4)
            if len(differences)==9:signal=sum(differences)/9
            elif len(differences)>9:signal+=(difference-signal)*2/10
            if signal is not None:values['macd_signal']=round(signal,4)
        if i:
            old=bars[i-1];change=b.close-old.close
            up=b.high-old.high;down=old.low-b.low
            tr=max(b.high-b.low,abs(b.high-old.close),abs(b.low-old.close))
            pd=up if up>down and up>0 else 0
            md=down if down>up and down>0 else 0
            if i<=14:
                gain+=max(change,0)/14;loss+=max(-change,0)/14
                atr+=tr/14;plus+=pd/14;minus+=md/14
            else:
                gain=(gain*13+max(change,0))/14;loss=(loss*13+max(-change,0))/14
                atr=(atr*13+tr)/14;plus=(plus*13+pd)/14;minus=(minus*13+md)/14
            if i>=14:
                values['rsi']=50.0 if gain==loss==0 else 100.0 if loss==0 else round(100-100/(1+gain/loss),2)
                pdi=100*plus/atr if atr else 0;mdi=100*minus/atr if atr else 0
                values.update(plus_di=round(pdi,2),minus_di=round(mdi,2))
                dx.append(100*abs(pdi-mdi)/(pdi+mdi) if pdi+mdi else 0)
                if len(dx)==14:adx=sum(dx)/14
                elif len(dx)>14:adx=(adx*13+dx[-1])/14
                if len(dx)>=14:values['adx']=round(adx,2)
        for period in (22,33,50):
            if len(closes)>=period:values['sma'+str(period)]=sum(closes[-period:])/period
        if i>=len(bars)-120:
            for key,value in values.items():result[key].append({'time':int(b.time.timestamp()),'value':value})
    return result


def momentum_bands(closes):
    """SMA-seeded MACD(12,26,9); Bollinger(20,2), population deviation.

    Keep intermediates unrounded. Caller supplies completed, contiguous bars.
    """
    result = {}
    if not closes or not all(isfinite(v) and v > 0 for v in closes):
        return result
    if len(closes) >= 20:
        window = closes[-20:]
        middle = sum(window) / 20
        deviation = (sum((v-middle)**2 for v in window) / 20)**0.5
        result.update(bb_middle=round(middle, 4), bb_upper=round(middle+2*deviation, 4),
                      bb_lower=round(middle-2*deviation, 4))
    if len(closes) >= 26:
        fast = sum(closes[:12]) / 12
        slow = sum(closes[:26]) / 26
        differences = []
        for index in range(12, len(closes)):
            fast += (closes[index]-fast)*2/13
            if index >= 26:
                slow += (closes[index]-slow)*2/27
            if index >= 25:
                differences.append(fast-slow)
        result['macd'] = round(differences[-1], 4)
        if len(differences) >= 9:
            signal = sum(differences[:9]) / 9
            for value in differences[9:]:
                signal += (value-signal)*2/10
            result.update(macd_signal=round(signal, 4), macd_histogram=round(differences[-1]-signal, 4))
    return result


def daily_pivots(candles, now):
    previous = [b for b in candles if b.time.astimezone(IST).date() < now.astimezone(IST).date()]
    if not previous:
        return None
    bar = max(previous, key=lambda b: b.time)
    h, l, c = bar.high, bar.low, bar.close
    if not all(isfinite(v) and v > 0 for v in (h, l, c)) or not l <= c <= h:
        return None
    p = (h + l + c) / 3
    values = [('R3', p + 2*(h-l)), ('R2', p+h-l), ('R1', 2*p-l),
              ('P', p), ('S1', 2*p-h), ('S2', p-h+l), ('S3', p-2*(h-l))]
    return {'method': 'Classic', 'source_date': bar.time.astimezone(IST).date().isoformat(),
            'levels': [{'name': name, 'price': round(value, 2)} for name, value in values],
            'note': 'Latest returned completed daily session; exchange-calendar coverage is not verified.'}
