"""Closed-candle observations, never an order recommendation."""
from datetime import timedelta
from app.services.indicators import ema
from app.services.crossover_context import assess_cross
from app.services.market_data import IST


def confirmed_pivots(bars, minutes, attr, high):
    """Two-left/two-right pivots in the last 80 bars, known before the latest bar (no look-ahead)."""
    pivots=[]
    for i in range(max(2,len(bars)-80),len(bars)-3):
        window=bars[i-2:i+3]
        if any(b.time-a.time!=timedelta(minutes=minutes) for a,b in zip(window,window[1:])):continue
        value=getattr(bars[i],attr)
        if all(value>getattr(b,attr) if high else value<getattr(b,attr) for b in window if b is not bars[i]):pivots.append((i,value))
    return pivots


def prior_structure(highs, lows):
    """UP: higher high and higher low; DOWN: lower high and lower low; else MIXED or UNKNOWN (too few pivots)."""
    if len(highs)<2 or len(lows)<2:return 'UNKNOWN'
    hh,hl=highs[-1][1]>highs[-2][1],lows[-1][1]>lows[-2][1]
    lh,ll=highs[-1][1]<highs[-2][1],lows[-1][1]<lows[-2][1]
    return 'UP' if hh and hl else 'DOWN' if lh and ll else 'MIXED'


def observations(bars, minutes, now):
    from app.services.structure_engine import frame_analysis
    if len(bars)<51:
        return {'status':'WARMING UP','events':[], 'summary':'More completed history required.'}
    current=frame_analysis(bars,minutes,now)
    previous=frame_analysis(bars[:-1],minutes,now)
    from app.services.pattern_watch import pattern_history
    patterns=pattern_history(bars,minutes,now,current.history_complete)
    from app.services.candle_patterns import candle_history
    candles=candle_history(bars,minutes,now,current.history_complete)
    if not current.as_of or current.as_of>now or not current.history_complete or current.direction in ('STALE','INCOMPLETE HISTORY','WARMING UP'):
        return {'status':'PAUSED','events':[], 'pattern_history':patterns,'candle_history':candles, 'summary':'Stale or incomplete history; interpretation paused.'}
    last,prior=bars[-1],bars[-2]
    events=[]
    def add(key,direction,title,meaning):
        events.append(dict(key=key,direction=direction,title=title,message=meaning,
            observed_at=current.as_of.isoformat(),time=int(last.time.timestamp())))
    closes=[b.close for b in bars]
    e30=ema(closes,30); old30=ema(closes[:-1],30)
    def cross(key,a,b,title,up,down):
        if a is None or b is None:return
        if a<=0<b:add(key,'UP',title+' bullish',up)
        elif a>=0>b:add(key,'DOWN',title+' bearish',down)
    adjacent=last.time-prior.time==timedelta(minutes=minutes)
    if adjacent:
        cross('EMA20_30',previous.ema20-old30,current.ema20-e30,'EMA20/30 crossover',
            f'EMA20 {current.ema20:.2f} crossed above EMA30 {e30:.2f}; short-term momentum turned upward. A close-cross back below weakens it.',
            f'EMA20 {current.ema20:.2f} crossed below EMA30 {e30:.2f}; short-term momentum turned downward. A close-cross back above weakens it.')
        cross('SMA22_33',sum(closes[-23:-1])/22-sum(closes[-34:-1])/33,sum(closes[-22:])/22-sum(closes[-33:])/33,'SMA22/33 crossover','SMA22 crossed above SMA33; faster average turned upward relative to the slower average.','SMA22 crossed below SMA33; faster average turned downward relative to the slower average.')
        cross('EMA20_SMA50',previous.ema20-sum(closes[-51:-1])/50,current.ema20-sum(closes[-50:])/50,'EMA20/SMA50 crossover','EMA20 crossed above SMA50; check price holding above both and the wider trend.','EMA20 crossed below SMA50; check price holding below both and the wider trend.')
        cross('RSI50',previous.rsi14-50,current.rsi14-50,'RSI50 crossing',
            f'RSI14 rose above 50 to {current.rsi14:.2f}; positive momentum, not an oversold-buy rule.',
            f'RSI14 fell below 50 to {current.rsi14:.2f}; negative momentum, not an automatic sell.')
        cross('DI',previous.plus_di-previous.minus_di,current.plus_di-current.minus_di,'Directional movement crossover',
            'Positive directional movement crossed above negative; use ADX to judge strength.',
            'Negative directional movement crossed above positive; use ADX to judge strength.')
        p,c=previous.technical,current.technical
        cross('MACD',p.get('macd_histogram'),c.get('macd_histogram'),'MACD signal crossover',
            'MACD crossed above its signal line; upward momentum is improving. Crosses can whipsaw in a range.',
            'MACD crossed below its signal line; downward momentum is increasing. Crosses can whipsaw in a range.')
        if p.get('supertrend_direction')!=c.get('supertrend_direction'):
            direction=c['supertrend_direction']
            add('SUPERTREND',direction,'Supertrend turned '+('bullish' if direction=='UP' else 'bearish'),
                f"Close switched the ATR10 x3 trailing band; reference {c['supertrend']:.2f}. It can reverse repeatedly in a range.")
        if current.adx14<20<=previous.adx14:
            add('REGIME','NEUTRAL','Weak trend / sideways risk','ADX14 fell below 20. Trend strength is weak; this does not prove a bounded range.')
        elif current.adx14>=25>previous.adx14:
            add('REGIME','UP' if current.plus_di>current.minus_di else 'DOWN','Trend strength increased',
                f'ADX14 rose to {current.adx14:.2f} above 25; DI indicates direction. ADX itself is not bullish or bearish.')
        if prior.close<=p['bb_upper'] and last.close>c['bb_upper']:
            add('BOLLINGER','UP','Close above upper Bollinger band','Price closed outside its 20/2 upper band: upward expansion, not a guaranteed breakout or reversal.')
        elif prior.close>=p['bb_lower'] and last.close<c['bb_lower']:
            add('BOLLINGER','DOWN','Close below lower Bollinger band','Price closed outside its 20/2 lower band: downward expansion, not a guaranteed breakout or reversal.')
        # Confirmed two-left/two-right pivots, known before the crossing bar.
        swing_highs=confirmed_pivots(bars,minutes,'high',True)
        swing_lows=confirmed_pivots(bars,minutes,'low',False)
        structure_before=prior_structure(swing_highs,swing_lows)
        for direction,attr in [('UP','high'),('DOWN','low')]:
            pivots=swing_highs if direction=='UP' else swing_lows
            if pivots:
                index,level=pivots[-1]
                crossed=prior.close<=level<last.close if direction=='UP' else prior.close>=level>last.close
                already=any(b.close>level if direction=='UP' else b.close<level for b in bars[index+3:-1])
                if crossed and not already:
                    opposite_trend='DOWN' if direction=='UP' else 'UP'
                    kind='CHOCH' if structure_before==opposite_trend else 'CONTINUATION' if structure_before==direction else 'UNCLEAR'
                    word='upward' if direction=='UP' else 'downward'
                    title={'CHOCH':'Change of character (swing break against the earlier trend)',
                           'CONTINUATION':'Break of structure (trend continuation)',
                           'UNCLEAR':'Confirmed swing break (earlier trend unclear)'}[kind]
                    note={'CHOCH':f'Earlier swings made {"lower highs and lower lows" if direction=="UP" else "higher highs and higher lows"}; this {word} break is the first sign the trend may be changing. It often fails, so wait for follow-through.',
                          'CONTINUATION':f'Earlier swings already pointed {word}; this break continues that trend.',
                          'UNCLEAR':'Earlier swings were mixed or too few to call a trend.'}[kind]
                    add('BOS_'+direction,direction,title,f'Completed close crossed confirmed swing {attr} {level:.2f}. {note} Two candles on each side confirmed the pivot; a close back across weakens it. Description of structure, not a buy or sell signal.')
                    events[-1]['structure']=kind
                    opposite=next((b for b in reversed(bars[-11:-1]) if (b.close<b.open if direction=='UP' else b.close>b.open)),None)
                    if opposite:
                        add('OB_'+direction,direction,'Order-block price candidate',f'Last opposite candle within 10 bars before this swing break: {opposite.low:.2f}–{opposite.high:.2f}. Full candle range; no proof of institutional orders, no retest guarantee.')
    if len(bars)>=3 and all(b.time-a.time==timedelta(minutes=minutes) for a,b in zip(bars[-3:],bars[-2:])):
        first=bars[-3]
        if last.low>first.high:add('FVG','UP','Bullish three-candle gap',f'Three-candle range gap {first.high:.2f}–{last.low:.2f}; a price-pattern candidate, not proof of missing trades or a guaranteed revisit.')
        elif last.high<first.low:add('FVG','DOWN','Bearish three-candle gap',f'Candle-range gap {last.high:.2f}–{first.low:.2f}; candidate only, no guaranteed revisit.')
    review=assess_cross(bars,minutes,current)
    for event in events:
        if event['key'] in ('EMA20_30','SMA22_33','EMA20_SMA50'):
            assessment=review if event['key']=='EMA20_30' else assess_cross(bars,minutes,current,22,33,'SMA','SMA') if event['key']=='SMA22_33' else assess_cross(bars,minutes,current,20,50,'EMA','SMA')
            event['assessment']=assessment
            event['message']=assessment['text']
    for key,label,args in [('EMA20_30','EMA20/30',()),('EMA20_SMA50','EMA20/SMA50',(20,50,'EMA','SMA'))]:
        candidate=review if not args else assess_cross(bars,minutes,current,*args)
        if adjacent and candidate.get('follow_through') and candidate.get('cross_age_bars') in (1,2,3) and candidate['verdict']=='SUPPORTING EVIDENCE':
            old_review=assess_cross(bars[:-1],minutes,previous,*args)
            if not old_review.get('follow_through') or old_review['verdict']!='SUPPORTING EVIDENCE':
                add(key+'_FOLLOW_THROUGH',candidate['direction'],label+' follow-through',candidate['text'])
                events[-1]['assessment']=candidate
    summary=('Weak trend / sideways risk' if current.adx14<20 else 'Bullish trend' if current.direction=='UPTREND' else 'Bearish trend' if current.direction=='DOWNTREND' else 'Mixed direction')
    patterns_now=[p for p in patterns if p['observed_at']==current.as_of.isoformat()]
    if minutes==15 and any(p['key']=='MACD_ADX' for p in patterns_now):
        events=[e for e in events if e['key']!='MACD']
    events+=patterns_now
    events += [c for c in candles if c['observed_at']==current.as_of.isoformat()]
    return dict(status='READY',crossover_review=review,summary=summary,as_of=current.as_of.isoformat(),events=events,pattern_history=patterns,candle_history=candles,
        context=f'EMA20/30 {"bullish" if current.ema20>e30 else "bearish" if current.ema20<e30 else "equal"}; RSI14 {current.rsi14:.2f}; ADX14 {current.adx14:.2f}.',
        caution='Indicators reuse price data; agreement is not independent proof. Range markets can produce repeated false crosses.')
