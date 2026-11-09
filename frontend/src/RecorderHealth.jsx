import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
import {recorderStatusLabel,nullRateText,ageText} from './recorderHealth.mjs';

export default function RecorderHealth(){
 const [state,setState]=useState({data:null,error:false});
 useEffect(()=>{
  let active=true,timer;
  const controller=new AbortController();
  async function refresh(){
   try{const data=await fetch(API+'/api/v1/recorder/health',{signal:controller.signal}).then(readJson);if(active)setState({data,error:false});}
   catch(e){if(active)setState(s=>({...s,error:true}));}
   finally{if(active)timer=setTimeout(refresh,60000);}
  }
  refresh();
  return()=>{active=false;clearTimeout(timer);controller.abort();};
 },[]);
 const data=state.data;
 const headline=state.error?{text:'Recorder status unavailable',tone:'warn'}:recorderStatusLabel(data?.status);
 return <section className="card recorderHealth" aria-label="Chain recorder health">
  <h2>Chain recorder</h2>
  <p className={'recorderHeadline '+headline.tone}><span className="statusDot"/><strong>{headline.text}</strong></p>
  <p className="muted">Every reading here is a count or age. Missing bid/ask is shown as missing, never as a zero price.</p>
  {data?.symbols?.length?<div className="recorderGrid">{data.symbols.map(item=>{
   const label=recorderStatusLabel(item.status);
   return <article key={item.symbol} className={'recorderItem '+label.tone}>
    <h3>{item.symbol}</h3>
    <p><b>{label.text}</b></p>
    <ul>
     <li>Last recorded: {ageText(item.latest_age_seconds)}</li>
     <li>Snapshots today: {item.snapshots_today} across {item.distinct_minutes_today} minutes</li>
     <li>Expiries recorded today: {item.expiries_today}</li>
     <li>{nullRateText(item.latest_bid_ask_null_rate)}</li>
    </ul>
   </article>;
  })}</div>:<p className="muted">{state.error?'Try again in a minute.':'No recorded chains for today yet.'}</p>}
  {data?.note&&<small className="muted">{data.note}</small>}
 </section>;
}
