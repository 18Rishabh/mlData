"""Closed candle morphology plus later price evidence; no forecast claims."""
from datetime import timedelta, time
from math import isfinite
from statistics import median
from app.models.schemas import Candle
from app.services.market_data import IST


def anatomy(bar):
    prices=(bar.open,bar.high,bar.low,bar.close)
    if not all(isfinite(v) and v>0 for v in prices) or not bar.low<=min(bar.open,bar.close)<=max(bar.open,bar.close)<=bar.high:
        return None
    span=bar.high-bar.low
    if span<=0:return None
    body=abs(bar.close-bar.open);upper=bar.high-max(bar.open,bar.close);lower=min(bar.open,bar.close)-bar.low
    return dict(span=span,body=body,upper=upper,lower=lower)


def shape_name(bar):
    a=anatomy(bar)
    if not a:return 'Flat / unavailable shape'
    if a['body']<=.1*a['span']:return 'Doji-like small body'
    if a['lower']>=2*a['body'] and a['upper']<=.15*a['span'] and a['body']<=.35*a['span']:
        return 'Long lower wick'
    if a['upper']>=2*a['body'] and a['lower']<=.15*a['span'] and a['body']<=.35*a['span']:
        return 'Long upper wick'
    return 'Up body' if bar.close>bar.open else 'Down body'


def candle_history(bars, minutes, now, complete=True):
    if minutes not in (5,15) or not complete:return []
    bars=[b for b in bars if b.time+timedelta(minutes=minutes)<=now]
    events=[];pending=[];session=[]
    def make(name,key,direction,stage,b,high,low,description,origin=None):
        side='above' if direction=='UP' else 'below'
        level=high if direction=='UP' else low
        invalid=low if direction=='UP' else high
        return dict(category='CANDLE WATCH',key=key,stage=stage,title=name,minutes=minutes,
            direction=direction,time=int(b.time.timestamp()),observed_at=(b.time+timedelta(minutes=minutes)).isoformat(),
            origin_at=origin,pattern_high=high,pattern_low=low,
            message=description,
            evidence=[f'Open {b.open:.2f}; high {b.high:.2f}; low {b.low:.2f}; close {b.close:.2f}.',f'Pattern range {low:.2f} to {high:.2f}.'],
            next_check=(f'Watch for a later closed {minutes}m candle {side} {level:.2f} within two candles.' if stage=='FORMED' and direction!='NEUTRAL' else
                        'Watch whether later closes hold the broken pattern range; compare the broader trend.' if stage=='FOLLOW_THROUGH' else 'Wait for a directional closed-bar break. This shape has no directional signal.'),
            invalidation=(f'A closed {minutes}m candle '+('below' if direction=='UP' else 'above')+f' {invalid:.2f} cancels this pattern view.' if direction!='NEUTRAL' else 'No directional setup to invalidate.'),
            cautions=['Candle shape and follow-through are observations, not a confirmed trend reversal or win rate.',
                      'No independent traded-volume confirmation on spot indices. Intraday thresholds are experimental.'])
    for b in bars:
        if not anatomy(b):session=[];pending=[];continue
        if session and (b.time-session[-1].time!=timedelta(minutes=minutes) or b.time.astimezone(IST).date()!=session[-1].time.astimezone(IST).date()):
            session=[];pending=[]
        # Freeze original pattern limits; expire or invalidate before checking a later close.
        remaining=[]
        for p in pending:
            elapsed=int((b.time-p['bar'].time).total_seconds()/(minutes*60))
            if elapsed>2 or (b.close<p['low'] if p['direction']=='UP' else b.close>p['high']):continue
            if (b.close>p['high'] if p['direction']=='UP' else b.close<p['low']):
                events.append(make(p['name']+' / range break',p['key']+'_FOLLOW',p['direction'],'FOLLOW_THROUGH',b,p['high'],p['low'],
                    f"A later {minutes}m close broke "+('above' if p['direction']=='UP' else 'below')+f" the {p['name']} range. This supports a possible "+('rebound' if p['direction']=='UP' else 'pullback')+', not a guaranteed continuation.',
                    (p['bar'].time+timedelta(minutes=minutes)).isoformat()))
            else:remaining.append(p)
        pending=remaining
        a=anatomy(b);shape=shape_name(b);found=[]
        if len(session)>=3:
            down=session[-3].close>session[-2].close>session[-1].close
            up=session[-3].close<session[-2].close<session[-1].close
            enough=a['span']>=.5*median(x.high-x.low for x in session[-14:])
            if enough and down and shape=='Long lower wick':found.append(('Hammer','HAMMER','UP',b.high,b.low))
            if enough and up and shape=='Long upper wick':found.append(('Shooting star','SHOOTING_STAR','DOWN',b.high,b.low))
            prior=session[-1];pa=anatomy(prior)
            if enough and pa and pa['body']>.1*pa['span'] and a['body']>=.5*a['span']:
                if down and prior.close<prior.open and b.close>b.open and b.open<=prior.close and b.close>=prior.open and (b.open<prior.close or b.close>prior.open):
                    found.append(('Bullish engulfing','ENGULF_UP','UP',max(b.high,prior.high),min(b.low,prior.low)))
                if up and prior.close>prior.open and b.close<b.open and b.open>=prior.close and b.close<=prior.open and (b.open>prior.close or b.close<prior.open):
                    found.append(('Bearish engulfing','ENGULF_DOWN','DOWN',max(b.high,prior.high),min(b.low,prior.low)))
        for name,key,direction,high,low in found:
            events.append(make(name,key,direction,'FORMED',b,high,low,
                f'{name} completed after three '+('falling' if direction=='UP' else 'rising')+' closes. A possible '+('rebound' if direction=='UP' else 'pullback')+' requires later price confirmation.'))
            pending.append(dict(name=name,key=key,direction=direction,bar=b,high=high,low=low))
        if not found and shape=='Doji-like small body':
            events.append(make('Doji / indecision','DOJI','NEUTRAL','CONTEXT',b,b.high,b.low,'Open and close are close together (body at most 10% of range). This describes indecision, not a reversal direction.'))
        session.append(b)
    return [e for e in events if e['time'] in {int(b.time.timestamp()) for b in bars[-120:]}]


def developing_candle(candles, minutes, now):
    """Partial 5/15m aggregate of contiguous COMPLETED 1m bars, never tick OHLC."""
    local=now.astimezone(IST)
    if minutes not in (5,15) or local.weekday()>=5 or not time(9,15)<=local.time().replace(tzinfo=None)<time(15,30):return None
    opening=local.replace(hour=9,minute=15,second=0,microsecond=0)
    start=opening+timedelta(minutes=int((local-opening).total_seconds()//60)//minutes*minutes)
    by_time={b.time:b for b in candles if start<=b.time<start+timedelta(minutes=minutes) and b.time+timedelta(minutes=1)<=now and not b.time.second and not b.time.microsecond}
    parts=sorted(by_time.values(),key=lambda b:b.time)
    if not parts or len(parts)>=minutes or any(b.time!=start+timedelta(minutes=i) or not anatomy(b) and not (isfinite(b.open) and b.open>0 and b.open==b.high==b.low==b.close) for i,b in enumerate(parts)):return None
    as_of=parts[-1].time+timedelta(minutes=1)
    if not 0<=(now-as_of).total_seconds()<=90:return None
    bar=Candle(time=start,open=parts[0].open,high=max(b.high for b in parts),low=min(b.low for b in parts),close=parts[-1].close)
    return dict(status='DEVELOPING',minutes=minutes,completed_minutes=len(parts),as_of=as_of.isoformat(),
                closes_at=(start+timedelta(minutes=minutes)).isoformat(),bar=bar.model_dump(mode='json'),
                shape=shape_name(bar),note='Incomplete candle from completed 1m bars; not tick-live. Shape can change. No Telegram alert before close and follow-through.')
