import {optionChartUsable,matchingOptionChart} from './optionChartState.mjs';
import TechnicalDetails from './TechnicalDetails';
import React,{useEffect,useState} from 'react';
import {Chart} from './Research';
import IndicatorSignals from './IndicatorSignals';
import {API,readJson} from './useDashboard';
export default function OptionChart({options}){
 const [strike,setStrike]=useState(''),[side,setSide]=useState('ce'),[enabled,setEnabled]=useState(false),[state,setState]=useState({});
 const [now,setNow]=useState(Date.now());
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);
 const selected=strike||String(options.rows.reduce((best,r)=>!best||Math.abs(r.strike-options.spot)<Math.abs(best.strike-options.spot)?r:best,null)?.strike||'');
 const identity=[options.symbol,options.expiry,selected,side].join('|');
 useEffect(()=>{
  if(!enabled)return;
  let active=true,timer,controller;
  async function load(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),45000);
   try{const query=new URLSearchParams({expiry:options.expiry,strike:selected,side});const data=await fetch(`${API}/api/v1/option-chart/${options.symbol}?${query}`,{signal:controller.signal}).then(readJson);if(!matchingOptionChart(data,options.symbol,options.expiry,selected,side))throw new Error("Contract mismatch");if(active)setState({identity,data});}
   catch{if(active)setState({identity,error:'Exact option chart unavailable. Check contract metadata or data access; no nearby contract is substituted.'});}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(load,60000);}
  }
  setState({});load();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[identity,enabled]);
 const data=state.identity===identity?state.data:null;
 const usable=optionChartUsable(data,now);
 return <section className="optionChart"><div className="card"><h3>Exact option-contract chart</h3><p>{options.symbol} · {options.expiry}. A bullish put premium is not a bullish index signal.</p><div className="controls"><label>Strike <select aria-label="Contract strike" value={selected} onChange={e=>setStrike(e.target.value)}>{options.rows.map(r=><option key={r.strike} value={r.strike}>{r.strike}</option>)}</select></label><label>Side <select aria-label="Contract side" value={side} onChange={e=>setSide(e.target.value)}><option value="ce">Call / CE</option><option value="pe">Put / PE</option></select></label><button onClick={()=>{if(!enabled)setStrike(selected);setEnabled(v=>!v);}}>{enabled?'Close option chart':'Load option chart'}</button></div><p className="muted">Chart signals only for this selected contract; Telegram continues monitoring the three indices. History refreshes every minute. No orders.</p>{enabled&&!data&&<p role="status">{state.error||'Loading exact-contract candles…'}</p>}</div>{enabled&&data&&<><Chart research={data.research} usable={usable} symbol={`${data.symbol} ${data.expiry} ${data.strike} ${data.side.toUpperCase()}`}/><IndicatorSignals research={data.research} usable={usable} option/><TechnicalDetails research={data.research} usable={usable}/></>}</section>;
}
