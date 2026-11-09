import React,{useEffect,useState,useRef} from 'react';
import {API,readJson} from './useDashboard';
import PriceChange from './PriceChange';
import {formatPrice as fmt,formatTimestamp,selectedQuote} from './presentation.mjs';
export default function Overview({symbol,onSelect,now,dashboard,dashboardError,references={state:null,error:''},onRows}){
 const [state,setState]=useState({rows:[],error:''});
 const [detail,setDetail]=useState(null),[edges,setEdges]=useState({left:false,right:false});
 const rail=useRef(null);
 useEffect(()=>{
  const element=rail.current;
  const update=()=>setEdges({left:element.scrollLeft>2,right:element.scrollLeft+element.clientWidth<element.scrollWidth-2});
  const observer=new ResizeObserver(update);observer.observe(element);update();
  element.addEventListener('scroll',update,{passive:true});
  return()=>{observer.disconnect();element.removeEventListener('scroll',update);};
 },[state.rows,references.state]);
 function scroll(direction){rail.current?.scrollBy({left:direction*rail.current.clientWidth*.75,behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});}
 const reference=references.state?.items.find(r=>r.name===detail);

 useEffect(()=>{
  let active=true,timer,controller;
  async function refresh(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),30000);
   try{const rows=await fetch(API+'/api/v1/overview',{signal:controller.signal}).then(readJson);if(active){setState({rows,error:''});onRows?.({rows,error:false});}}
   catch(e){if(active){setState(s=>({...s,error:'Index monitor disconnected'}));onRows?.({rows:[],error:true});}}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(refresh,10000);}
  }
  refresh();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[]);
 const rows=state.rows.length?state.rows:['NIFTY','BANKNIFTY','SENSEX'].map(symbol=>({symbol,status:'connecting',spot:null,change_pct:null,source_at:null}));
 return <section className="marketStrip" aria-label="Market prices and index selection">
 <div className="tickerRow"><button className="tickerArrow" aria-label="Scroll market prices left" disabled={!edges.left} onClick={()=>scroll(-1)}>&lsaquo;</button>
 <nav ref={rail} className="marketRail" aria-label="Select an index or inspect a reference level">{rows.map(row=>{
  const r=selectedQuote(row,symbol,dashboard);
  const age=r.source_at?(now-Date.parse(r.source_at))/1000:null;
  const stale=Boolean(r.symbol===symbol?dashboardError:state.error)||age==null||!Number.isFinite(age)||age>15||age< -5;
  return <button className="tickerItem" key={r.symbol} aria-label={`Select ${r.symbol}`} aria-pressed={symbol===r.symbol} onClick={()=>{onSelect(r.symbol);setDetail(null);}}><span className="tickerName">{r.symbol}</span><strong>{fmt(r.spot)}</strong><PriceChange change={r.change} percent={r.change_pct}/><small title={formatTimestamp(r.source_at)}>{stale?'Snapshot':r.status==='ready'?'Live':r.status}</small></button>;
 })}
 {['INDIA VIX','GIFT NIFTY','DOW JONES'].map(name=>{
  const row=references.state?.items.find(r=>r.name===name);
  const age=row?.source_at?(now-Date.parse(row.source_at))/1000:null;
  const label=references.error?'Disconnected':row?.level==null?'Unavailable':age==null||!Number.isFinite(age)||age<0?'Time unverified':age>Math.max(60,(row.published_refresh_seconds||0)*2)?'Snapshot':'Recent quote';
  return <button className="tickerItem referenceTicker" key={name} aria-expanded={detail===name} aria-controls="referenceDetail" onClick={()=>setDetail(old=>old===name?null:name)}><span className="tickerName">{name}</span><strong>{fmt(row?.level)}</strong><PriceChange change={row?.change} percent={row?.change_pct}/><small>{!references.state&&!references.error?'Connecting':label}</small><span aria-hidden="true">&#9432;</span></button>;
 })}</nav>
 <button className="tickerArrow" aria-label="Scroll market prices right" disabled={!edges.right} onClick={()=>scroll(1)}>&rsaquo;</button></div>
 {(edges.left||edges.right)&&<span className="tickerHint">Swipe or use the arrows for more markets</span>}
 {state.error&&<p className="warning tickerHint" role="status">{state.error}. Other index prices may be earlier snapshots.</p>}
 {references.error&&<p className="warning tickerHint" role="status">Reference feed disconnected. Tap a reference for details.</p>}
 <div id="referenceDetail" hidden={!detail} className="referenceDetail"><div><b>{detail} / information only</b><p>{references.error||reference?.note||'Waiting for a provider response.'}</p><small>{formatTimestamp(reference?.source_at)} / {reference?.provider||'Provider unavailable'}</small><p className="muted">Reference levels do not change the selected index or setup analysis.</p></div><button onClick={()=>setDetail(null)} aria-label="Close reference details">Close</button></div>
 </section>;
}
