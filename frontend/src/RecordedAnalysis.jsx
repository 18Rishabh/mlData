import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
import {formatNumber as fmt} from './presentation.mjs';
const stamp=v=>v?new Date(v).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Unavailable';
export default function RecordedAnalysis({symbol,kind}){
 const [data,setData]=useState(null),[error,setError]=useState(''),[minutes,setMinutes]=useState(5),[strike,setStrike]=useState('');
 useEffect(()=>{
  let active=true,timer,controller;
  async function load(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
   try{const value=await fetch(API+'/api/v1/'+kind+'/'+symbol,{signal:controller.signal}).then(readJson);if(active){setData(value);setError('');}}
   catch{if(active)setError('Recorded analysis unavailable; displayed records may be from an earlier response.');}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(load,30000);}
  }
  load();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[symbol,kind]);
 const comparison=data?.comparisons?.find(c=>c.minutes===minutes);
 const strikes=[...new Set((comparison?.rows||[]).map(r=>r.strike))].sort((a,b)=>a-b);
 const selected=strikes.includes(Number(strike))?Number(strike):strikes.reduce((best,n)=>Math.abs(n-data.spot)<Math.abs(best-data.spot)?n:best,strikes[0]);
 return <section className="card researchCard">
 <span className="eyebrow">{symbol} / RECORDED ANALYSIS</span>
 <h3>{kind==='journal'?'Setup journal':'Same-contract option changes'}</h3>
 {error&&<p className="warning">{error}</p>}
 {!data?<p>Loading recorded observations...</p>:kind==='journal'?<>
 <p className="muted">{data.note} Latest 100 entries, retained for 30 days. First observations are not new trade signals.</p>
 {!data.items?.length&&<p>No setup observations recorded yet. Fresh market-session data is required.</p>}
 <div className="alertFeed">{data.items?.map((s,i)=><details className="alert" key={s.id+'-'+s.observed_at+'-'+i}><summary>{s.state} / {s.level_name} / {stamp(s.observed_at)}</summary>
 <p>{s.observation}</p><p>Trigger {fmt(s.trigger)} / Invalidation {fmt(s.invalidation)}</p>
 <p>{s.invalidation_rule}</p><ul>{s.evidence.map(e=><li key={e}>{e}</li>)}</ul><ul className="warning">{s.concerns.map(e=><li key={e}>{e}</li>)}</ul></details>)}</div>
 </>:<>
 <p className="muted">Recorded snapshots, not necessarily live quotes. Contracts match by expiry, strike and side. OI changes do not identify buyers versus writers.</p>
 <p>Expiry: {data.expiry||'Unavailable'} / Latest recorded: {stamp(data.as_of)}</p>
 <div className="controls">{[5,15].map(m=><button key={m} aria-pressed={minutes===m} onClick={()=>setMinutes(m)}>{m} minutes</button>)}
 <label>Strike <select value={selected??''} onChange={e=>setStrike(e.target.value)} disabled={!strikes.length}>{!strikes.length&&<option value="">No matched contracts</option>}{strikes.map(s=><option value={s} key={s}>{fmt(s,0)}</option>)}</select></label></div>
 <p>Baseline: {stamp(comparison?.from)}</p>
 {comparison?.status!=='recorded'?<p className="warning">No matching baseline recorded for this interval. We do not substitute a different expiry or trading day.</p>:
 <div className="optionLegs">{comparison.rows.filter(r=>r.strike===selected).map(r=><article key={r.side}><h4>{r.side==='CE'?'Call':'Put'}</h4><dl className="metrics"><dt>OI change</dt><dd>{fmt(r.oi_change,0)}</dd><dt>Premium change</dt><dd>{fmt(r.ltp_change)}</dd><dt>IV change (percentage points)</dt><dd>{fmt(r.iv_change)}</dd></dl></article>)}</div>}
 <p className="muted">Baseline is at or up to two minutes before the requested time. Actual timestamps above define the comparison. Missing values remain unavailable.</p>
 </>}
 </section>;
}
