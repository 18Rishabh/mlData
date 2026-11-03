import React from 'react';
import {formatNumber as fmt} from './presentation.mjs';
import {orderedZones,zoneDistance} from './zonePresentation.mjs';
const stamp=v=>v?new Date(v).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',hour12:false})+' IST':'Unavailable';
export default function LiquidityZones({research,options,usable}){
 const bar=research?.chart_bars?.['5']?.at(-1),price=bar?.close;
 const frame=research?.frames?.find(f=>f.minutes===5);
 const fresh=usable&&frame?.history_complete&&['UPTREND','DOWNTREND','MIXED'].includes(frame.direction);
 const zones=orderedZones(research?.zones,price);
 const distance=z=>{const d=zoneDistance(z,price);return d===null?'Distance unavailable':d===0?'Inside zone':`${fmt(Math.abs(d))} pts ${d>0?'above':'below'} closed price`;};
 const atm=Number.isFinite(options?.spot)?[...(options?.rows||[])].sort((a,b)=>Math.abs(a.strike-options.spot)-Math.abs(b.strike-options.spot))[0]:null;
 return <section className="card liquidityZones" aria-label="Liquidity and demand supply zones">
 <div className="tableHeader"><div><span className="eyebrow">PRICE STRUCTURE / 5 MIN</span><h3>Demand &amp; supply zones</h3></div><span className={'pill '+(fresh?'':'warning')}>{fresh?'Closed-bar context':'Historical / incomplete'}</span></div>
 <p className="muted">Demand marks a confirmed price low; supply marks a confirmed price high. These are candidate reaction areas, not observed buy/sell orders.</p>
 <small>Compared with last completed 5m close: {fmt(price)} / {stamp(frame?.as_of)}. Chart overlay: Supply / demand.</small>
 {!fresh&&<p className="warning">Live interpretation paused. Distances describe the recorded candle, not the current market.</p>}
 <div className="zoneGrid">{[['DEMAND','Demand candidate','up'],['SUPPLY','Supply candidate','down']].map(([kind,label,tone])=>{const z=zones.find(z=>z.kind.includes(kind));return <article key={kind} className="zoneSummary"><span className={fresh?tone:'muted'}>{label}</span><strong>{z?`${fmt(z.low)} – ${fmt(z.high)}`:'Unavailable'}</strong><p>{z?distance(z):'No confirmed candidate in the available bars.'}</p>{z&&<small>Confirmed {stamp(z.confirmed_at)}</small>}</article>;})}</div>
 <details><summary>All recorded zones ({research?.zones?.length||0}) and invalidation</summary><p>Nearest candidates are shown above. Demand is removed after a later completed 5m close below its low; supply after a close above its high. A touch does not guarantee a bounce.</p>{zones.map((z,i)=><p key={i}><b>{z.kind}: {fmt(z.low)} – {fmt(z.high)}</b> / {distance(z)} / confirmed {stamp(z.confirmed_at)}</p>)}{!Number.isFinite(price)&&<p>Closed price unavailable; zone distances cannot be calculated.</p>}</details>
 <details><summary>Potential liquidity reference levels</summary><p>Previous-day and opening-range highs/lows are places to watch price behaviour. Stops and resting orders at these levels are not visible in our feed.</p><div className="levelLegend">{(research?.levels||[]).filter(l=>['support','resistance'].includes(l.kind)).map(l=><span key={l.name}>{l.name} <b>{fmt(l.price)}</b></span>)}</div>{!(research?.levels||[]).some(l=>['support','resistance'].includes(l.kind))&&<p>Reference levels unavailable.</p>}</details>
 <details><summary>Option activity / liquidity limits</summary><p>ATM strike {fmt(atm?.strike)} / expiry {options?.expiry||'unavailable'} / {fresh?'latest received snapshot':'historical snapshot'}</p><div className="zoneGrid">{[['Call','ce'],['Put','pe']].map(([label,key])=><div key={key}><b>{label}</b><p>Volume {fmt(atm?.[key+'_volume'],0)} / OI {fmt(atm?.[key+'_oi'],0)}</p></div>)}</div><small>Chain received {stamp(options?.received_at)}</small><p>Volume and open interest show activity, not guaranteed execution liquidity. Open Options for bid/ask spreads and displayed quantities. Full order-book depth is not available here. Missing values are shown as —.</p></details>
 </section>;
}
