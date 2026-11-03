import React,{useEffect,useState} from 'react';
import {formatPrice as price} from './presentation.mjs';

export function niftyPlan(research,usable,now){
 const wait=reason=>({label:'WAIT',reason});
 const combined=research?.buying_watch;
 if(combined?.signal){
  const age=(now-Date.parse(combined.as_of))/1000;
  if(!usable||!Number.isFinite(age)||age<0||age>15)return wait('Fresh, complete market data is required.');
  return {label:combined.signal,reason:combined.reasons?.join(' '),setup:combined.setup};
 }
 const view=research?.market_view;
 const age=(now-Date.parse(view?.as_of))/1000;
 if(!usable||view?.status!=='READY'||!Number.isFinite(age)||age<0||age>90)return wait('Fresh, complete market data is required.');
 const side=view?.option_watch?.side;
 const chainAge=(now-Date.parse(view?.option_watch?.received_at))/1000;
 if(!Number.isFinite(chainAge)||chainAge<0||chainAge>15)return wait('Option quotes need a fresh update.');
 if(!['CE','PE'].includes(side)||view.option_watch.signal!==side+' WATCH')return wait('The current market and option screens do not agree on a candidate.');
 const direction=side==='CE'?'UP':'DOWN';
 const higher=research.frames?.find(f=>f.minutes===15);
 const higherAge=(now-Date.parse(higher?.as_of))/1000;
 if(!higher?.history_complete||higher.direction!==(side==='CE'?'UPTREND':'DOWNTREND')||!Number.isFinite(higherAge)||higherAge<0||higherAge>1020)return wait('Completed 15m context does not support this side.');
 const setup=research.setups?.find(s=>s.state==='CONFIRMED'&&s.direction===direction&&[s.trigger,s.invalidation].every(Number.isFinite)&&Number.isFinite(Date.parse(s.observed_at))&&now-Date.parse(s.observed_at)>=0&&now-Date.parse(s.observed_at)<=420000);
 if(!setup)return wait('No fresh confirmed setup with numeric invalidation supports this side.');
 return {label:side+' WATCH',reason:'Existing closed-bar and option screens agree. Review the retest and budget before considering a trade.',setup};
}

export default function NiftyPlan({research,usable,symbol='NIFTY'}){
 const [now,setNow]=useState(Date.now());
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);
 const plan=niftyPlan(research,usable,now);
 return <section className="card"><span className="eyebrow">{symbol} / PERSONAL PLAN</span><h3>{plan.label}</h3><p>{plan.reason}</p>
  {plan.setup&&<dl className="metrics"><dt>Underlying trigger</dt><dd>{price(plan.setup.trigger)}</dd><dt>Underlying invalidation</dt><dd>{price(plan.setup.invalidation)}</dd><dt>Next reference, not a target</dt><dd>{price(plan.setup.next_level)}</dd></dl>}
  <p>₹1,00,000 capital · ₹3,000 per trade · ₹5,000 per day shared across NIFTY and SENSEX. Explore a contract below, then open its risk scenarios to check your budget.</p>
  <p className="muted">Intraday watch only, not an entry instruction or saved position. No validated profitable strategy yet. Overnight direction is WAIT until a separate daily/hourly and event review is available; the overnight calculator only checks risk.</p>
 </section>;
}
