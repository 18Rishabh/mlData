"""Conservative, explainable intraday combination; no orders or profit estimate."""
from math import isfinite
from app.services.market_data import timestamp


def finite(v):
    return type(v) in (int,float) and isfinite(v)


def fresh(value, now, seconds):
    stamp=timestamp(value)
    return stamp is not None and 0 <= (now-stamp).total_seconds() <= seconds


def assess(research, chain, usable, now, option_lots=None):
    result=dict(signal='WAIT', reasons=[], checks=[], as_of=now.isoformat(), setup=None,
                note='Intraday combination only. Option profitability and a good purchase price are not established.')
    view=research.market_view
    higher_frame=next((f for f in research.frames if f.minutes==15),None)
    higher_direction=getattr(higher_frame,'direction',None)
    higher_current=(usable and getattr(higher_frame,'history_complete',False) and
                    fresh(getattr(higher_frame,'as_of',None),now,1020))
    result['market_direction']=higher_direction if higher_current else 'UNAVAILABLE'
    option=view.get('option_watch') or {}
    from app.services.greek_review import review
    result['greek_review']=review(option,now,usable)
    result['options']={k:option.get(k) for k in ('status','expiry','received_at','observations','contracts')}
    result['oi_leaders']={}
    if not usable or not fresh(chain.received_at,now,15) or (chain.source_at and not fresh(chain.source_at,now,15)):
        result.update(reasons=['Fresh live market and option data required.'],options={},oi_leaders={},greek_review=review({},now,False))
        return result
    for side in ('ce','pe'):
        rows=[r for r in chain.rows if finite(getattr(r,side+'_oi')) and getattr(r,side+'_oi')>0]
        result['oi_leaders'][side.upper()]=[dict(strike=r.strike,oi=getattr(r,side+'_oi')) for r in
            sorted(rows,key=lambda r:(-getattr(r,side+'_oi'),r.strike))[:2]]
    five=research.level_watch.get('5',{})
    fifteen=research.level_watch.get('15',{})
    vals=five.get('values') or {}
    close=five.get('close')
    if not all(finite(v) for v in [close]+[vals.get(k) for k in ('DEMA10','DEMA20','DEMA50')]):
        result['reasons']=['DEMA10/20/50 warm-up incomplete (DEMA50 needs 99 candles).']
        return result
    side='CE' if close>vals['DEMA10']>vals['DEMA20']>vals['DEMA50'] else 'PE' if close<vals['DEMA10']<vals['DEMA20']<vals['DEMA50'] else None
    direction={'CE':'UP','PE':'DOWN'}.get(side)
    def check(name, passed, reason):
        result['checks'].append(dict(name=name,passed=bool(passed),reason=reason))
        if not passed:result['reasons'].append(reason)
    check('DEMA alignment',side is not None,'5m close and DEMA10/20/50 are mixed; no directional combination.')
    check('Fresh closed bars',five.get('status')=='READY' and fifteen.get('status')=='READY' and
          fresh(five.get('as_of'),now,420) and fresh(fifteen.get('as_of'),now,1020),'Fresh complete 5m and 15m history required.')
    if side is None:
        # A missing directional candidate is not a failed contract/Greek check.
        # Keep the valid two-sided Greek observations available to the UI.
        result['not_assessed']=['15m agreement','Momentum','Confirmed setup',
                                'Room to reference','Option screen','Greeks and IV change',
                                'Required move vs typical move']
        frame=next((f for f in research.frames if f.minutes==5),None)
        result['metrics']={k:getattr(frame,k,None) for k in ('adx14','rsi14','atr14')}
        return result
    higher=fifteen.get('values') or {}
    higher_values=[fifteen.get('close')]+[higher.get(k) for k in ('DEMA10','DEMA20','DEMA50')]
    aligned=all(finite(v) for v in higher_values) and side and all(
        a>b if side=='CE' else a<b for a,b in zip(higher_values,higher_values[1:]))
    check('15m agreement',aligned,'15m DEMA10/20/50 does not confirm the same direction.')
    frame=next((f for f in research.frames if f.minutes==5),None)
    adx=getattr(frame,'adx14',None);rsi=getattr(frame,'rsi14',None);atr=getattr(frame,'atr14',None)
    result['metrics']=dict(adx14=adx,rsi14=rsi,atr14=atr)
    check('Trend strength',finite(adx) and adx>=20,'5m ADX below 20 or unavailable: sideways risk.')
    check('Momentum',finite(rsi) and ((50<=rsi<=70) if side=='CE' else (30<=rsi<=50) if side=='PE' else False),
          'RSI is missing, opposing or extended for this side.')
    check('Extension',finite(atr) and atr>0 and abs(close-vals['DEMA20'])<=1.5*atr,'Move exceeds 1.5 ATR from DEMA20 or ATR is missing; wait for a retest.')
    setup=next((s for s in research.setups if s.get('state')=='CONFIRMED' and s.get('direction')==direction and
                fresh(s.get('observed_at'),now,420) and all(finite(s.get(k)) for k in ('trigger','invalidation'))),None)
    check('Confirmed setup',setup is not None,'No fresh confirmed setup with numeric trigger/invalidation for this side.')
    refs=five.get('resistance' if side=='CE' else 'support') or []
    risk=(close-setup['invalidation'] if side=='CE' else setup['invalidation']-close) if setup else None
    room=(refs[0]['price']-close if side=='CE' else close-refs[0]['price']) if refs else None
    holding=setup and (close>=setup['trigger'] if side=='CE' else close<=setup['trigger'])
    check('Room to reference',holding and finite(risk) and risk>0 and finite(room) and room>=1.5*risk,
          'Trigger not held, invalidation invalid, or less than 1.5x underlying risk to the next known reference; missing room also means WAIT.')
    check('Option screen',side and option.get('status')=='READY' and option.get('signal')==side+' WATCH' and
          fresh(option.get('received_at'),now,15) and fresh(view.get('as_of'),now,90) and
          view.get('status')=='READY' and view.get('phase')=='SUPPORTED' and view.get('direction')==direction and
          not (view.get('short_term') or {}).get('conflicts_with_broader'),
          'Broader direction or ATM option screen does not support buying this side; check spread, IV, Greeks and expiry.')
    greek=next((c for c in result['greek_review']['contracts'] if c.get('side')==side),None)
    greek_ok=greek is not None and greek.get('buying_ok')
    check('Greeks and IV change',greek_ok,'Greeks / IV: '+('; '.join(greek['reasons']) if greek else 'Matching contract assessment unavailable.'))
    from app.services.entry_risk import entry_risk
    contract=next((c for c in option.get('contracts') or [] if c.get('side')==side),None)
    expiry=option.get('expiry') or chain.expiry
    risk=entry_risk(chain.symbol,side,contract,chain.spot,atr,expiry,now,(option_lots or {}).get((chain.symbol,expiry)))
    result['entry_risk']=risk
    if risk['status']!='OK':
        risk_reason='Break-even check unavailable: missing '+', '.join(risk['missing'])+'.'
    else:
        risk_reason=(f"Index must move about {risk['required_move_points']:.0f} points in 30 min just to break even "
                     f"(spread, charges, decay); a typical 30-min move is about {risk['typical_move_points']:.0f}. {risk['verdict']}.")
    check('Required move vs typical move',risk['passed'],risk_reason)
    if risk['caution']:
        result['cautions']=[risk_reason]
    if not greek_ok and result['reasons']:
        # Put the actionable volatility blocker in the compact alert's first two reasons.
        result['reasons'].insert(0,result['reasons'].pop())
    if not result['reasons']:
        result.update(signal=side+' WATCH',setup={k:setup.get(k) for k in ('id','trigger','invalidation','next_level')},
                      reasons=['5m/15m DEMA alignment, trend/momentum, confirmed setup, room and option screen agree. Review the retest and option risk before entry.'])
    result['dema_explanation']='10 = faster response; 20 = short trend; 50 = slower context. Ordered lines describe alignment, not three independent confirmations.'
    return result
