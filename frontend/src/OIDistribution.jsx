import React,{useState} from 'react';
import {oiDistribution} from './oiDistribution.mjs';
import {formatNumber,formatPrice,formatTimestamp} from './presentation.mjs';
export default function OIDistribution({options,usable=false}){
 const [all,setAll]=useState(false);
 const view=oiDistribution(options,all);
 return <details className="card oiDistribution"><summary>OI by strike — calls and puts</summary>
 <p>{options.symbol} / monitored expiry {options.expiry} / received {formatTimestamp(options.received_at)}</p>
 <p className={usable?'muted':'warning'}>{usable?'Latest received chain; exchange OI age is not independently verified.':'Historical / unverified snapshot. Live interpretation paused.'}</p>
 <details><summary>What is this and how do I read it?</summary><p>Open interest counts outstanding contracts in the provider’s reported units. Longer bars show greater OI at that strike. Calls and puts share one scale: the largest reported OI in this expiry. Changes use the previous-day baseline, when available.</p><p>Concentration does not prove support, resistance or option writing. This is OI by strike, not a price/time profile or executable liquidity. Missing OI remains unavailable; zero means a reported zero.</p></details>
 <label><input type="checkbox" checked={all} onChange={e=>setAll(e.target.checked)}/> Show all strikes</label>
 <p className="muted">{view.rows.length} of {view.total} strikes / {all?'all returned strikes':'up to nine nearest to this snapshot’s index price'}. The separate expiry explorer does not change this monitored-expiry view.</p>
 {!view.rows.length&&<p>{!all&&!view.nearby?'Index price unavailable for nearby selection; choose Show all strikes.':'No strikes available.'}</p>}
 <div className="oiRows">{view.rows.map(row=><article key={row.strike}><h4>Strike {formatPrice(row.strike)}</h4>{row.legs.map(leg=><div className="oiLeg" key={leg.side}><div><span>{leg.side==='ce'?'Call':'Put'}</span><strong>{leg.value===null?'Unavailable':formatNumber(leg.value,0)}</strong><small>Change {leg.change===null?'unavailable':formatNumber(leg.change,0)}</small></div>{leg.width!==null&&<div className="oiTrack" aria-hidden="true"><span className={leg.side} style={{width:`${leg.width}%`}}/></div>}</div>)}</article>)}</div>
 </details>;
}
