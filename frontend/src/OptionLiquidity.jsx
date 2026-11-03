import React,{useState} from 'react';
import {formatNumber as fmt} from './presentation.mjs';
import {optionLiquidity} from './optionLiquidity.mjs';
export default function OptionLiquidity({options,usable=false}){
 const [selected,setSelected]=useState('');
 const rows=options?.rows||[];
 const nearest=[...rows].sort((a,b)=>Math.abs(a.strike-options.spot)-Math.abs(b.strike-options.spot))[0];
 const row=rows.find(r=>String(r.strike)===selected)||nearest;
 return <section className="card"><div className="tableHeader"><div><span className="eyebrow">CONTRACT LIQUIDITY / TOP OF BOOK</span><h3>Option bid/ask &amp; spread</h3></div><label>Strike <select value={row?String(row.strike):''} onChange={e=>setSelected(e.target.value)} aria-label="Liquidity strike">{rows.map(r=><option key={r.strike} value={String(r.strike)}>{fmt(r.strike,0)}</option>)}</select></label></div>
 <p className={usable?'muted':'warning'}>{usable?'Latest received chain snapshot; exchange quote age is not independently verified.':'Historical / unverified snapshot. Current liquidity assessment paused.'}</p>
 <details><summary>What do bid, ask and spread mean?</summary><p>Bid is the best displayed buying price. Ask is the best displayed selling price. Spread is the difference between them; a wider gap may increase the cost of entering or exiting.</p></details>
 <div className="zoneGrid">{['ce','pe'].map(side=>{const quote=optionLiquidity(row,side);return <article key={side} className="zoneSummary"><h4>{side==='ce'?'Call':'Put'} / {fmt(row?.strike,0)}</h4><dl className="metrics">{[['Bid',row?.[side+'_bid']],['Ask',row?.[side+'_ask']],['Spread',quote.spread],['Spread %',quote.percent],['Bid quantity',row?.[side+'_bid_quantity']],['Ask quantity',row?.[side+'_ask_quantity']]].map(([label,value])=><React.Fragment key={label}><dt>{label}</dt><dd>{fmt(value)}</dd></React.Fragment>)}</dl><p>{quote.status}</p><small>Contract ID {row?.[side+'_security_id']||'unavailable'}</small></article>;})}</div>
 <p className="muted">Expiry {options?.expiry||'unavailable'} / received {options?.received_at?new Date(options.received_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'unavailable'}. Spread % uses the bid/ask midpoint. Quantities are broker-reported units, not converted to lots. Displayed orders can change; they do not guarantee execution or reveal hidden liquidity.</p></section>;
}
