import React,{useState} from 'react';
import {optionMeaning} from './optionMeaning.mjs';
import {formatNumber as fmt} from './presentation.mjs';
export default function StrikeGuide({options,usable}){
 const [selected,setSelected]=useState(null);
 const rows=options?.rows||[];
 const row=rows.find(r=>r.strike===selected)||rows.reduce((a,b)=>!a||Math.abs(b.strike-options.spot)<Math.abs(a.strike-options.spot)?b:a,null);
 return <section className="card strikeGuide" aria-label="Understand an option strike"><h3>What is happening at this strike?</h3><p>Read calls and puts separately. This chain does not identify FII, DII, Pro or Client positions at a strike.</p>
 <label>Explain strike <select aria-label="Explain strike" value={row?.strike??''} onChange={e=>setSelected(Number(e.target.value))}>{rows.map(r=><option key={r.strike} value={r.strike}>{fmt(r.strike,0)}</option>)}</select></label>
 <div className="reportGrid">{row&&['ce','pe'].map(side=>{const m=optionMeaning(row,side,options.spot,usable);return <article key={side}><h4>{side==='ce'?'Call (CE)':'Put (PE)'}</h4><b>{m.title}</b><p>{m.text}</p>{m.pattern&&<><p>{m.pattern}</p><p>Premium change {fmt(m.priceChange)} · OI change {fmt(m.oiChange,0)}</p><p>{m.moneyness} · Premium {fmt(row[side+'_ltp'])}</p><p className="muted">{m.caution}</p></>}</article>;})}</div>
 <details><summary>Beginner guide: buy, sell, long and short</summary><p>Buying an option opens a long position; selling can open a short position or close an existing long. An OI increase alone cannot distinguish the initiator. A put buyer and a call buyer have different directional exposures, and either may be hedging.</p><p>A large call-OI strike is a concentration to watch, not guaranteed resistance; large put OI is not guaranteed support. Compare price reaction, liquidity and expiry.</p></details></section>;
}
