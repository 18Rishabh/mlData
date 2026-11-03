import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
import {formatPrice,formatTimestamp} from './presentation.mjs';

export function PaperPlanResults({data}){
 if(!data)return <p>Loading prospective plans...</p>;
 return <><p>{data.note}</p>{data.error&&<p className="warning">{data.error}</p>}
 <p>Risk profile: ₹1,00,000 capital · ₹3,000 per trade · ₹5,000 shared daily limit. Plans are not sized or filled; no account risk has been reserved.</p>
 {!data.items?.length&&<p>No plans recorded for this date. Startup and data recovery establish a baseline; old setups are not replayed.</p>}
 <div className="contractCompareGrid">{(data.items||[]).map(item=><article key={item.id}><h4>{item.symbol} / {item.plan.contract.side} / {item.status.replaceAll('_',' ')}</h4>
 <small>Recorded {formatTimestamp(item.created_at)}</small>
 {item.monitoring_overdue&&<p className="warning">Monitoring overdue. This is not a current active signal.</p>}
 <dl className="metrics">{[['Expiry',item.plan.contract.expiry],['Strike',formatPrice(item.plan.contract.strike)],['Original trigger',formatPrice(item.plan.trigger)],['Original invalidation',formatPrice(item.plan.invalidation)],['Original ask per unit',formatPrice(item.plan.contract.ask)],['Last observed bid per unit',formatPrice(item.latest_quote?.bid)],['Observed bid minus original ask',formatPrice(item.observed_change_per_unit)]].map(([label,value])=><React.Fragment key={label}><dt>{label}</dt><dd>{value}</dd></React.Fragment>)}</dl>
 <p>Quote observed {formatTimestamp(item.latest_quote?.received_at)}. {item.finished_at?'Plan ended '+formatTimestamp(item.finished_at)+'.':''} This quote is not an exit fill. Costs excluded.</p>
 <details><summary>Original rule and contract</summary><p>{item.plan.rule}</p><p>Contract {item.plan.contract.security_id} / rule {item.plan.version}. {item.plan.profile.sizing_status}</p></details>
 </article>)}</div></>;
}

export default function PaperPlans(){
 const [day,setDay]=useState(()=>new Date(Date.now()+19800000).toISOString().slice(0,10));
 const [data,setData]=useState(null),[error,setError]=useState('');
 useEffect(()=>{
  if(!/^\d{4}-\d{2}-\d{2}$/.test(day))return;
  let active=true,timer,controller;setData(null);setError('');
  async function poll(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
   try{const result=await fetch(API+'/api/v1/paper-plans?day='+day,{signal:controller.signal}).then(readJson);if(active){setData(result);setError('');}}
   catch{if(active){setData(null);setError('Paper-plan review unavailable. No current status can be confirmed.');}}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(poll,30000);}
  }
  poll();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[day]);
 return <section className="card"><h3>Daily prospective plan review</h3><label>Session date (IST) <input type="date" value={day} onChange={e=>{setDay(e.target.value);setData(null);}}/></label>
 <p>Intraday held-retest observations for NIFTY and SENSEX. No real or simulated orders.</p>
 {error?<p className="warning" role="alert">{error}</p>:<PaperPlanResults data={data}/>}</section>;
}
