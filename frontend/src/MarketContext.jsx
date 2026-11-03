import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';

const value=n=>typeof n==='number'&&Number.isFinite(n)?n.toLocaleString('en-IN',{maximumFractionDigits:2}):'Unavailable';
const percent=n=>typeof n==='number'&&Number.isFinite(n)?`${n>0?'+':''}${n.toFixed(2)}%`:'Unavailable';
const stamp=s=>s?new Date(s).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false})+' IST':'Unavailable';

export function MarketContextResults({context,error=''}){
 const data=context?.data;
 return <section className="newsSources" aria-label="NSE market context">
  <h3>Market context <span className="pill">NSE end of day</span></h3>
  <p>Participation, volatility and sector performance from a completed session. Separate from headline sentiment and live broker quotes.</p>
  {(error||context?.error)&&<p className="warning" role="status">{error||context.error}</p>}
  {!context&&!error&&<p role="status">Loading market context...</p>}
  {context&&!context.enabled&&<p>Market context is disabled on this server.</p>}
  {context?.enabled&&!data&&<p>Completed-session context is unavailable. Missing data does not mean a neutral market.</p>}
  {data&&<>
   <p><strong>Effective NSE session: {data.as_of}</strong> / retrieved {stamp(data.fetched_at)}. {context.status==='cached_unavailable'||error?'Cached / refresh unavailable.':'Historical EOD data; not live.'}</p>
   {['stock_breadth','index_breadth'].map(key=>{const row=data[key]||{};return <p key={key}><strong>{key==='stock_breadth'?'Stock participation':'Index participation'}:</strong> {value(row.up)} up / {value(row.down)} down / {value(row.unchanged)} unchanged. {row.reading||'Reading unavailable'}.</p>;})}
   <p><strong>India VIX:</strong> {value(data.vix?.level)} / day {percent(data.vix?.change_1d_pct)}. VIX describes volatility expectations, not market direction.</p>
   <div className="newsList">{data.indices?.map(row=><article className="card" key={row.name}><strong>{row.name}</strong><p>Close: {value(row.close)}</p>{['1D','1W','1M'].map(period=>{const ret=row.returns?.[period];return <p key={period}>{period}: {percent(ret?.percent)}{ret?.base_date?` / base session ${ret.base_date}`:''}</p>;})}</article>)}</div>
   {!data.indices?.length&&<p>NIFTY / BANKNIFTY performance unavailable.</p>}
   {['gainers','losers'].map(direction=><p key={direction}><strong>{direction==='gainers'?'Leading sectors / indices':'Lagging sectors / indices'}:</strong> {data.movers?.[direction]?.length?data.movers[direction].map(r=>`${r.name} ${percent(r.percent)}`).join('; '):'Unavailable'}</p>)}
   {data.missing?.length>0&&<p className="warning">Partial coverage: {data.missing.join(', ')} unavailable.</p>}
   {data.warnings?.map((note,i)=><p className="warning" key={i}>NSE note: {note}</p>)}
   <p className="muted">Price returns exclude dividends. Stock and index breadth measure different universes. No SENSEX data or CE/PE entry signal in this panel.</p>
  </>}
  <details><summary>Telegram briefings and data source</summary>
   <p>{context?.policy||'Uses the existing Telegram news bot for clearly labelled morning and closing briefings.'}</p>
   <p>Briefings: {context?.briefings_enabled?'Enabled on the news bot':'Disabled or not configured'}. Telegram acceptance does not prove phone receipt.</p>
   {context?.deliveries?.slice(0,5).map(r=><p key={r.id}>{r.kind} / NSE session {r.as_of} / {r.status} / {stamp(r.started_at)}</p>)}
   <a href="https://www.nseindia.com/nse-mcp" target="_blank" rel="noopener noreferrer">NSE source and limitations</a>
  </details>
 </section>;
}

export default function MarketContext(){
 const [context,setContext]=useState(null),[error,setError]=useState('');
 useEffect(()=>{
  let active=true,timer,controller;
  async function refresh(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
   try{const data=await fetch(API+'/api/v1/market-context',{signal:controller.signal}).then(readJson);if(active){setContext(data);setError('');}}
   catch{if(active)setError('Market-context refresh failed. Any displayed snapshot is cached EOD data.');}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(refresh,60000);}
  }
  refresh();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[]);
 return <MarketContextResults context={context} error={error}/>;
}
