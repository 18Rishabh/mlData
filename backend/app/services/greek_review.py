"""Matched-contract IV observations and local long-option sensitivities."""
from math import isfinite
from app.services.market_data import timestamp, IST


def numeric(value):
    return type(value) in (int,float) and isfinite(value)


def review(option, now, usable=True):
    result=dict(status='UNAVAILABLE',contracts=[],reason='Fresh option receipts required.',
                note='Per-unit local sensitivities, all else unchanged; not forecasts or attribution of actual premium changes. Theta time unit unverified.')
    received=timestamp(option.get('received_at'))
    source=timestamp(option.get('source_at'))
    if (not usable or option.get('status')!='READY' or not received or
        not 0 <= (now-received).total_seconds() <= 15 or
        (source and not 0 <= (now-source).total_seconds() <= 15)):
        return result
    obs=option.get('observations') or {}
    start,end=timestamp(obs.get('from')),timestamp(obs.get('to'))
    matched_window=(obs.get('status')=='READY' and obs.get('expiry')==option.get('expiry') and
        start and end and end==received and 300 <= (end-start).total_seconds() <= 360 and
        start.astimezone(IST).date()==end.astimezone(IST).date())
    for c in option.get('contracts') or []:
        side=c.get('side');delta,gamma,theta,vega,iv=[c.get(k) for k in ('delta','gamma','theta','vega','iv')]
        valid=(side in ('CE','PE') and all(numeric(v) for v in (delta,gamma,theta,vega,iv)) and
               (0<delta<=1 if side=='CE' else -1<=delta<0) and gamma>=0 and theta<=0 and vega>=0 and iv>0)
        item={k:c.get(k) for k in ('side','strike','security_id','delta','gamma','theta','vega','iv')}
        item.update(status='READY' if valid else 'UNAVAILABLE',buying_ok=False,iv_state='UNAVAILABLE',iv_change_pp=None,
                    reasons=[],effects={},received_at=option.get('received_at'),expiry=option.get('expiry'))
        result['contracts'].append(item)
        if not valid:
            item['reasons']=['Greeks or IV missing/inconsistent; buying assessment withheld.']
            continue
        # Do not extrapolate a timed theta loss without provider unit documentation.
        item['effects']=dict(underlying_up_one=delta,underlying_down_one=-delta,
            delta_change_up_one=gamma,delta_change_down_one=-gamma,
            iv_up_one_pp=vega,iv_down_one_pp=-vega if iv>1 else None)
        observation=next((o for o in obs.get('contracts',[]) if o.get('side')==side and
            o.get('strike')==c.get('strike') and c.get('security_id') and o.get('security_id')==c['security_id']),None) if matched_window else None
        change=(observation or {}).get('iv_change')
        if not numeric(change) or iv-change<=0:
            item['reasons']=['Matched recent IV comparison unavailable; wait rather than assume IV is stable.']
            continue
        previous=iv-change
        relative=100*change/previous
        rapid=abs(change)>=1 or abs(relative)>=10
        state=('RAPID IV RISE' if change>0 else 'RAPID IV FALL') if rapid else 'IV RISING' if change>.1 else 'IV FALLING' if change<-.1 else 'IV LITTLE CHANGED'
        stress=vega*change
        ask=c.get('ask')
        stress_pct=100*abs(stress)/ask if numeric(ask) and ask>0 else None
        if not all(numeric(v) for v in (previous,relative,stress)) or (stress_pct is not None and not numeric(stress_pct)):
            item['reasons']=['IV sensitivity calculation is outside finite numeric range; assessment withheld.']
            continue
        item.update(iv_state=state,iv_change_pp=round(change,4),previous_iv=round(previous,4),
                    iv_relative_change_pct=round(relative,2),window_from=obs['from'],window_to=obs['to'],
                    iv_only_sensitivity=round(stress,4),iv_sensitivity_pct_of_ask=round(stress_pct,2) if stress_pct is not None else None)
        if rapid:
            item['reasons'].append('Rapid IV fall can hurt bought CE and PE premiums; wait for stabilization.' if change<0 else
                'Rapid IV rise may inflate the entry premium; a reversal in IV can hurt a new buyer. Wait rather than chase.')
        if stress_pct is None:
            item['reasons'].append('Valid ask required to scale IV sensitivity against premium.')
        elif stress_pct>=5:
            item['reasons'].append('Local vega x observed IV change reaches 5% of ask; material IV sensitivity, not realized P&L.')
        item['buying_ok']=not item['reasons']
        if item['buying_ok']:
            item['reasons']=['IV change passes the experimental shock screen; this does not establish cheap premium or future stability.']
    result.update(status='READY' if result['contracts'] else 'UNAVAILABLE',reason=None if result['contracts'] else 'No comparable contracts.')
    return result
