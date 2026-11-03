import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
import {formatNumber} from './presentation.mjs';

export function PerformanceResults({data}){
 if(!data)return <p>Loading archived observations...</p>;
 if(data.enabled===false)return <p>{data.note||'Monitoring disabled.'}</p>;
 return <><p><b>Reliability: {data.reliability||'Not established'}</b></p>
 <p>{data.start} to {data.end} (IST). {data.sent} sent records; {data.with_acknowledgement_time} have precise API acknowledgement times. {data.decisions?.cooldown_suppressed||0} candidates suppressed by cooldown.</p>
 <p>{data.note}</p><p>Below: fixed 15-minute outcome. A positive move is not a profitable trade. Small or overlapping samples cannot establish trustworthiness.</p>
 <div className="performanceCards">{(data.items||[]).map((r,i)=>{const h=r.horizons['15'];return <article className="strikeCard" key={i}><b>{r.period} / {r.symbol} / {r.direction}</b><p>{r.kind} / {r.alerts} alerts</p><p>Measured: {h.sample_size}. Positive directional move: {h.positive_share==null?'Unavailable':formatNumber(h.positive_share*100,1)+'%'}.</p><p>Median directional change: {h.median_directional_return_pct==null?'Unavailable':formatNumber(h.median_directional_return_pct,3)+'%'}.</p><details><summary>Coverage, horizons and rule version</summary><p>Rule version: {r.version==='unknown'?'Unknown (legacy record)':r.version.slice(0,12)}</p>{Object.entries(r.horizons).map(([m,v])=><p key={m}>{m} min: {Object.entries(v.counts).map(([k,n])=>`${k.replaceAll('_',' ')}: ${n}`).join('; ')}. Median directional change {v.median_directional_return_pct==null?'unavailable':formatNumber(v.median_directional_return_pct,3)+'%'}.</p>)}</details></article>})}</div>
 {!data.items?.length&&<p>No sent alerts in this date window. That is not evidence of success or failure.</p>}
 <details><summary>Recording and delivery coverage</summary><p>Monitor minutes: {Object.entries(data.monitoring_minutes||{}).map(([k,v])=>`${k}: ${v}`).join('; ')||'No archived monitoring coverage.'}</p><p>Send attempts: {Object.entries(data.attempts||{}).map(([k,v])=>`${k.replaceAll('_',' ')}: ${v}`).join('; ')||'Legacy delivery details unavailable.'}</p><p>API acceptance is not a read receipt. Missing candles, session boundaries and unknown old delivery times are excluded from measured outcomes.</p></details></>;
}

function Report(){
 const [days,setDays]=useState('7'),[group,setGroup]=useState('day'),[end,setEnd]=useState(''),[refresh,setRefresh]=useState(0);
 const [state,setState]=useState({data:null,error:''});
 useEffect(()=>{const c=new AbortController();let active=true;const timer=setTimeout(()=>c.abort(),20000);setState({data:null,error:''});
 const query=new URLSearchParams({days,group,...(end?{end}:{})});
 fetch(API+'/api/v1/alert-performance?'+query,{signal:c.signal}).then(readJson).then(data=>{if(active)setState({data,error:''});}).catch(()=>{if(active)setState({data:null,error:'Performance archive unavailable. No reliability conclusion can be drawn.'});}).finally(()=>clearTimeout(timer));
 return()=>{active=false;c.abort();clearTimeout(timer);};},[days,group,end,refresh]);
 return <><div className="filterBar"><label>Window<select aria-label="Window" value={days} onChange={e=>setDays(e.target.value)}><option value="1">One day</option><option value="7">Seven days</option><option value="31">31 days</option></select></label><label>Group by<select aria-label="Group by" value={group} onChange={e=>setGroup(e.target.value)}><option value="day">Day</option><option value="week">Week (Monday)</option></select></label><label>Ending date (IST)<input aria-label="Ending date (IST)" type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label><button onClick={()=>setRefresh(v=>v+1)}>Refresh review</button></div>{state.error?<p role="alert">{state.error}</p>:<PerformanceResults data={state.data}/>}</>;
}

export default function AlertPerformance(){
 const [open,setOpen]=useState(false);
 return <section className="card"><h3>Alert performance review</h3><p>Daily and weekly observations from the durable archive. Evidence confidence is not a measured success probability.</p><button aria-expanded={open} onClick={()=>setOpen(v=>!v)}>{open?'Close performance review':'Open performance review'}</button>{open&&<Report/>}</section>;
}
