import React from 'react';
import NewsAssessment from './NewsAssessment';

const stamp=value=>value?new Date(value).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false})+' IST':'Unavailable';
const signed=value=>(value>0?'+':'')+value.toFixed(2);

export default function NewsCatalysts({items=[]}){
 if(!items.length)return <p className="muted">No recent qualifying news alerts recorded. This does not mean there is no important news; check feed coverage below.</p>;
 return <section aria-label="Important news and observed market reaction"><h3>Important alerts &amp; market reaction</h3><p className="muted">Price changes around when this app discovered the news. Other news and existing trends can explain the move.</p><div className="newsList">{items.map(item=>{
  const r=item.relevance||{}, reaction=item.reaction;
  return <article key={item.id} className="newsItem warning">
   <div className="newsTags"><span className="pill warning">{r.stage||'Reported development'}</span><span>{r.category||'Market news'}</span><span>{item.status==='api_accepted'?'Telegram accepted':item.status==='queued'?'Queued':'Delivery unconfirmed'}</span></div>
   <h4><a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}</a></h4>
   <p><strong>Why it matters: </strong>{r.reason}</p>{r.explanation&&<p>{r.explanation}</p>}
   <NewsAssessment assessment={item.assessment} historical/>
   <div className="newsMeta"><span>{item.source}</span><span>First seen {stamp(item.first_seen)}</span><span>{item.discovery_delay_seconds==null?'Publication time/delay unavailable':`Discovered ${(item.discovery_delay_seconds/60).toFixed(1)} min after publication`}</span></div>
   <details><summary>Observed moves: before / after discovery</summary>
    <p>{reaction?.explanation||'No recorded candle comparison available for this alert.'}</p>
    {reaction?.indices?.map(index=><div key={index.symbol}><strong>{index.symbol}</strong><div className="newsTags">{index.windows.map(w=><span className={'pill '+(w.status==='measured'?(w.percent>0?'up':w.percent<0?'down':'neutral'):'neutral')} key={w.minutes}>{w.minutes<0?'5m before':`${w.minutes}m after`}: {w.status==='measured'?`${signed(w.percent)}% (${signed(w.points)} pts)`:w.status==='pending'?'Pending':'Unavailable'}</span>)}</div></div>)}
    {reaction?.as_of&&<small>Last assessed {stamp(reaction.as_of)}. Completed 1-minute candles; first-seen minute is the reference, not the verified speech time.</small>}
   </details><p className="muted">No CE/PE buy signal. Check the technical setup, option price and risk limits.</p>
  </article>;
 })}</div></section>;
}
