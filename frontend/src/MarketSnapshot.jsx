import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
import {snapshot,sensexFiveBarReturn} from './marketSnapshot.mjs';
const number=(n,d=2)=>typeof n==='number'&&Number.isFinite(n)?n.toLocaleString('en-IN',{maximumFractionDigits:d}):'Unavailable';
const percent=n=>typeof n==='number'&&Number.isFinite(n)?`${n>0?'+':''}${n.toFixed(2)}%`:'Unavailable';

export default function MarketSnapshot({data,usable,symbol,now,references,overview}){
 const [context,setContext]=useState(null),[sensexHistory,setSensexHistory]=useState(null);
 useEffect(()=>{let active=true,timer,controller;async function refresh(){
  controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
  try{const next=await fetch(API+'/api/v1/market-context',{signal:controller.signal}).then(readJson);if(active)setContext(next);}
  catch{if(active)setContext(null);}finally{clearTimeout(timeout);if(active)timer=setTimeout(refresh,60000);}
 }refresh();return()=>{active=false;clearTimeout(timer);controller?.abort();};},[]);
 useEffect(()=>{if(data?.provider!=='dhan'){setSensexHistory(null);return;}
  let active=true,timer,controller;async function refresh(){
  controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),45000);
  try{const next=await fetch(API+'/api/v1/history/SENSEX',{signal:controller.signal}).then(readJson);if(active)setSensexHistory(next);}
  catch{if(active)setSensexHistory(null);}finally{clearTimeout(timeout);if(active)timer=setTimeout(refresh,3600000);}
 }refresh();return()=>{active=false;clearTimeout(timer);controller?.abort();};},[data?.provider]);
 const s=snapshot(data,usable,now,references,overview), eod=context?.status==='eod'?context.data:null;
 const sensex=data?.provider==='dhan'?sensexFiveBarReturn(sensexHistory,now):null;
 const weekly=name=>{const row=eod?.indices?.find(r=>r.name===name);const value=row?.returns?.['1W'];return value?.base_date?percent(value.percent):'Unavailable';};
 const trend=s.direction==='UP'?'Upward':s.direction==='DOWN'?'Downward':s.direction==='MIXED'?'Mixed':'Unavailable';
 return <section className="card marketSnapshot" aria-labelledby="market-snapshot-title">
  <div className="snapshotHead"><div><span className="eyebrow">{symbol} / AT A GLANCE</span><h2 id="market-snapshot-title">Market snapshot</h2></div><span className="snapshotTrend">{trend} context</span></div>
  <div className="snapshotGrid">
   <div><span>RSI / 5 min close</span><strong>{number(s.rsi)}</strong><small>{s.zone}</small></div>
   <div><span>Price zone</span><strong>{s.priceZone||'Unavailable / no match'}</strong><small>Confirmed price-pivot candidates</small></div>
   <div><span>Put / call OI ratio</span><strong>{number(s.pcr)}</strong><small>Positioning, not direction</small></div>
   <div><span>OI change / CE · PE</span><strong>{number(s.ceOi,0)} / {number(s.peOi,0)}</strong><small>Versus previous day</small></div>
   <div><span>ATM IV / CE · PE</span><strong>{s.ceIv==null?'Unavailable':`${number(s.ceIv)}%`} / {s.peIv==null?'Unavailable':`${number(s.peIv)}%`}</strong><small>Implied volatility</small></div>
   <div><span>India VIX</span><strong>{number(s.vix)}</strong><small>Volatility, not direction</small></div>
   <div><span>Crude oil</span><strong>Unavailable</strong><small>No verified price feed</small></div>
   <div><span>USD / INR</span><strong>Unavailable</strong><small>No verified price feed</small></div>
  </div>
  <div className="snapshotReturns"><h3>Index returns</h3><p className="muted">Day: fresh quote versus previous close. NIFTY / BANKNIFTY: NSE 1W completed-session return{eod?.as_of?` as of ${eod.as_of}`:' unavailable'}. SENSEX: five returned close-to-close intervals{sensex?` ${sensex.base} to ${sensex.asOf}`:' unavailable'}; missing provider bars cannot be ruled out. Neither is a live week-to-date return.</p>
  <table><thead><tr><th scope="col">Index</th><th scope="col">Day</th><th scope="col">1 week / EOD</th></tr></thead><tbody>{[['NIFTY','NIFTY 50'],['BANKNIFTY','NIFTY BANK'],['SENSEX',null]].map(([key,name])=><tr key={key}><th scope="row">{key}</th><td>{percent(s.daily[key])}</td><td>{name?weekly(name):percent(sensex?.percent)}</td></tr>)}</tbody></table></div>
  <p className="muted">RSI zones are conventional thresholds, not reversal signals. OI cannot identify buyers or writers. Missing or stale readings are unavailable.</p>
 </section>;
}
