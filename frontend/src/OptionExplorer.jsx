import OptionChart from './OptionChart';
import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
import {formatPrice as price,formatTimestamp,freshness} from './presentation.mjs';
import OptionRisk from './OptionRisk.jsx';

export function explorerSnapshot(data,symbol,expiry){
 return data?.options?.symbol===symbol&&data.options.expiry===expiry?data:null;
}

export function ExpiryComparison({baseline,selected,usable,now}){
 if(!selected||selected.expiry===baseline.expiry)return null;
 const anchor=baseline.rows.reduce((best,r)=>!best||Math.abs(r.strike-baseline.spot)<Math.abs(best.strike-baseline.spot)?r:best,null);
 const match=selected.rows.find(r=>r.strike===anchor?.strike);
 const fresh=usable&&freshness(baseline.received_at,now,15).fresh&&freshness(selected.received_at,now,15).fresh;
 return <section className="card"><h3>Same strike, different expiries</h3><p className={fresh?'muted':'warning'}>{fresh?'Recent received snapshots; these are separate contracts and may have different lot sizes.':'Historical comparison / current interpretation paused.'} Prices are not simultaneous; exchange quote ages are not independently verified.</p><p>Reference strike: {price(anchor?.strike)} / nearest to the monitored index snapshot.</p>
  {!match?<p className="warning">The selected expiry has no matching strike. No nearby strike is substituted.</p>:<div className="riskResults">{[[baseline,anchor],[selected,match]].map(([chain,row])=><article key={chain.expiry}><h4>{chain.expiry}</h4><small>Received {formatTimestamp(chain.received_at)}</small><dl className="metrics">{['ce','pe'].map(side=><React.Fragment key={side}><dt>{side==='ce'?'Call':'Put'} bid / ask per unit</dt><dd>{price(row[side+'_bid'])} / {price(row[side+'_ask'])}</dd><dt>{side==='ce'?'Call':'Put'} IV %</dt><dd>{price(row[side+'_iv'])}</dd></React.Fragment>)}</dl></article>)}</div>}
 </section>;
}

export default function OptionExplorer({options,usable}){
 const [selected,setSelected]=useState(''),[list,setList]=useState({values:[],error:''}),[state,setState]=useState({data:null,error:''});
 const [now,setNow]=useState(Date.now());
 const symbol=options.symbol,target=selected||options.expiry;
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);
 useEffect(()=>{
  let active=true,timer,controller;
  async function load(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
   try{const data=await fetch(API+'/api/v1/option-expiries/'+symbol,{signal:controller.signal}).then(readJson);if(active)setList({values:data.expiries,error:''});}
   catch{if(active)setList(old=>({...old,error:'Expiry list unavailable. Existing monitoring is unchanged.'}));}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(load,60000);}
  }
  load();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[symbol]);
 useEffect(()=>{
  let active=true,timer,controller;setState({data:null,error:''});
  async function load(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),45000);
   try{const data=await fetch(API+'/api/v1/option-explorer/'+symbol+'?expiry='+encodeURIComponent(target),{signal:controller.signal}).then(readJson);if(active)setState({data,error:''});}
   catch{if(active)setState(old=>({...old,error:'Selected expiry refresh failed. Current scenarios are paused.'}));}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(load,5000);}
  }
  load();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[symbol,target]);
 const data=explorerSnapshot(state.data,symbol,target);
 const currentUsable=Boolean(usable&&!state.error&&freshness(data?.options?.received_at,now,15).fresh);
 return <><section className="card expiryExplorer"><div className="tableHeader"><div><h3>Explore an expiry</h3><p>Monitoring and recorded comparisons keep using {options.expiry}. This selection only changes the explorer below.</p></div><label>Expiry <select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Monitored expiry / {options.expiry}</option>{selected&&!list.values.includes(selected)&&<option value={selected}>{selected} / no longer listed</option>}{list.values.filter(value=>value!==options.expiry).map(value=><option key={value} value={value}>{value}</option>)}</select></label></div><small>Up to four nearest listed expiries, plus a configured monitoring expiry. No account or order changes.</small>{list.error&&<p className="warning">{list.error}</p>}{state.error&&<p className="warning" role="status">{state.error}</p>}{data?.metadata_error&&<p className="warning">{data.metadata_error}</p>}</section>
  {data?<><OptionChart key={symbol+target} options={data.options}/><ExpiryComparison baseline={options} selected={data.options} usable={currentUsable} now={now}/><OptionRisk key={symbol+'-'+target} options={data.options} usable={currentUsable} metadataAt={data.metadata_at}/></>:<section className="card"><p>{state.error?'Expiry data unavailable. No previous selection is substituted.':'Loading selected expiry and contract metadata…'}</p></section>}
 </>;
}
