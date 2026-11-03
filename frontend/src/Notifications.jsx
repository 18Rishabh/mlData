import React,{useEffect,useRef,useState} from 'react';
import {Bell,BellOff,CheckCheck,Volume2} from 'lucide-react';
import {API,readJson} from './useDashboard';
import AuthStatus from './AuthStatus';
import AlertPerformance from './AlertPerformance';
import {RecordedAssessment} from './MarketAssessment';
import {alertHelp} from './presentation.mjs';
import {LevelReferences} from './LevelWatch';
import GreekReview from './GreekReview';
function loadRead(){try{const v=JSON.parse(localStorage.getItem('desk-read-alerts')||'[]');return Array.isArray(v)?v.filter(x=>typeof x==='string').slice(-500):[];}catch{return [];}}
function beep(context){
 const oscillator=context.createOscillator(),gain=context.createGain();
 oscillator.connect(gain);gain.connect(context.destination);oscillator.frequency.value=740;
 gain.gain.setValueAtTime(0.08,context.currentTime);
 gain.gain.exponentialRampToValueAtTime(0.001,context.currentTime+0.4);
 oscillator.start();oscillator.stop(context.currentTime+0.4);
 oscillator.onended=()=>{oscillator.disconnect();gain.disconnect();};
}
function Notifications({onUnread}){
 const [state,setState]=useState(null),[error,setError]=useState(''),[sound,setSound]=useState(false);
 const [index,setIndex]=useState('ALL'),[kind,setKind]=useState('ALL'),[unreadOnly,setUnreadOnly]=useState(false);
 const [read,setRead]=useState(loadRead),[testMessage,setTestMessage]=useState('');
 const audio=useRef(null),enabled=useRef(false),seen=useRef(null),filters=useRef({index,kind});
 filters.current={index,kind};
 useEffect(()=>{
  let active=true,timer,controller;
  async function poll(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
   try{
    const data=await fetch(API+'/api/v1/notifications',{signal:controller.signal}).then(readJson);
    if(!active)return;
    const f=filters.current;
    const fresh=seen.current!==null&&data.items.some(e=>!seen.current.has(e.id)&&Date.now()-Date.parse(e.created_at)<120000&&(f.index==='ALL'||e.symbol===f.index)&&(f.kind==='ALL'||e.kind===f.kind));
    seen.current=new Set(data.items.map(e=>e.id));setState(data);setError('');
    if(fresh&&enabled.current&&audio.current?.state==='running')beep(audio.current);
   }catch{if(active)setError('Alert feed disconnected. Previously recorded alerts may still appear below.');}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(poll,10000);}
  }
  poll();return()=>{active=false;clearTimeout(timer);controller?.abort();audio.current?.close();};
 },[]);
 const items=state?.items||[];
 const unread=items.filter(e=>!read.includes(e.id)).length;
 useEffect(()=>{onUnread?.(unread);},[unread,onUnread]);
 function mark(ids){setRead(previous=>{const next=[...new Set([...previous,...ids])].slice(-500);try{localStorage.setItem('desk-read-alerts',JSON.stringify(next));}catch{}return next;});}
 async function ensureAudio(){
  const Audio=window.AudioContext||window.webkitAudioContext;
  if(!Audio)throw new Error();
  audio.current=audio.current||new Audio();await audio.current.resume();return audio.current;
 }
 async function toggle(){
  if(sound){enabled.current=false;setSound(false);return;}
  try{await ensureAudio();enabled.current=true;setSound(true);}
  catch{setTestMessage('Sound unavailable. Visual alerts remain available.');}
 }
 async function test(){try{beep(await ensureAudio());setTestMessage('Test tone played on this device. This is not a market alert.');}catch{setTestMessage('Sound unavailable in this browser.');}}
 const visible=items.filter(e=>(index==='ALL'||e.symbol===index)&&(kind==='ALL'||e.kind===kind)&&(!unreadOnly||!read.includes(e.id)));
 return <>
 <div className="pageIntro"><span className="eyebrow">ALERT CENTRE / {unread} UNREAD</span><h2>Understand what changed.</h2><p>Important changes across all three indices. Read the evidence and the next check before interpreting a setup.</p></div>
 <section className="card"><h3>Why no alert?</h3><p className="muted">Alerts report qualifying changes, not every price move. A candidate is unconfirmed.</p>
 {error?<p className="warning">Monitoring status unavailable; the details below may be out of date.</p>:!state?<p>Checking monitoring status...</p>:!state.enabled?<p>Market monitoring is off.</p>:<div className="trendCards">{Object.entries(state.monitoring||{}).map(([symbol,item])=><article key={symbol}><h4>{symbol}</h4><strong>{item.reason}</strong><p>{item.candidate_count||0} unconfirmed candidates</p><small>Last check: {item.last_checked?new Date(item.last_checked).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Not yet checked'}</small><small className="block">Last evaluated candle: {item.last_candle?new Date(item.last_candle).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Unavailable'}</small></article>)}</div>}
 {state?.checkpoint_error&&<p className="warning">{state.checkpoint_error}</p>}</section>
 <AuthStatus/>
 <div className="deliveryGrid"><section className="card"><Bell size={20}/><h3>Market monitoring</h3><strong>{error?'Connection lost':state===null?'Connecting':state.enabled?'Scheduled monitor on':'Monitor off'}</strong><p className="muted">Fresh closed-bar changes only. Recent checkpoints can resume across adjacent candles after a short restart. Gaps establish a new baseline; repeated conditions have a cooldown.</p></section>
 <section className="card"><Volume2 size={20}/><h3>This browser</h3><strong>{sound?'Sound enabled':'Sound muted'}</strong><p className="muted">Keep this page active. Mobile browsers can suspend sound in the background.</p><div className="controls"><button onClick={toggle} aria-pressed={sound}>{sound?<BellOff size={16}/>:<Bell size={16}/>} {sound?'Mute':'Enable sound'}</button><button onClick={test}>Test sound</button></div><p role="status" className="muted">{testMessage}</p></section>
 <section className="card"><Bell size={20}/><h3>Phone push / Telegram</h3><strong>{state?.telegram_enabled?'Enabled in server settings':'Not configured'}</strong><p className="muted">Confirmed setups and combined DEMA / level watches share one new push per index every 15 minutes. Cancellation of a previously pushed setup bypasses this wait. Other indicator observations stay in this feed.</p><details><summary>How to enable phone alerts</summary><p>Create your personal bot with Telegram BotFather, start a chat with it, then add TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID and TELEGRAM_ENABLED=true to your private .env file. Restart the app. Keep credentials out of screenshots.</p><p className="muted">Enablement is not a delivery test. Per-event delivery status and errors appear here.</p></details></section></div>
 {(error||state?.delivery_error)&&<p className="error" role="alert">{error||state.delivery_error}</p>}
 {Object.entries(state?.errors||{}).map(([symbol,message])=><p className="warning" key={symbol}>{symbol}: {message}</p>)}
 {state?.audit_error&&<p className="warning">{state.audit_error}</p>}
 <AlertPerformance/>
 <section className="card"><div className="tableHeader"><h3>Recorded changes</h3><button onClick={()=>mark(visible.map(e=>e.id))} disabled={!visible.some(e=>!read.includes(e.id))}><CheckCheck size={16}/> Mark visible as read</button></div>
 <div className="filterBar"><label>Index<select value={index} onChange={e=>setIndex(e.target.value)}>{['ALL','NIFTY','BANKNIFTY','SENSEX','SYSTEM'].map(s=><option key={s} value={s}>{s==='ALL'?'All indices':s}</option>)}</select></label><label>Condition<select aria-label="Condition" value={kind} onChange={e=>setKind(e.target.value)}><option value="ALL">All conditions</option>{Object.entries(alertHelp).map(([key,v])=><option key={key} value={key}>{v.title}</option>)}</select></label><label className="checkLabel"><input type="checkbox" checked={unreadOnly} onChange={e=>setUnreadOnly(e.target.checked)}/> Unread only</label></div>
 <p className="muted">Index and condition filters apply to this list and browser sound. Telegram settings are unchanged. Read status is saved on this device.</p>
 <div className="alertFeed">{visible.map(e=>{const help=alertHelp[e.kind]||{title:e.kind,why:'A configured condition changed.',check:'Review the chart and data freshness.'};return <article data-category={e.kind} className={'alert eventCard '+(!read.includes(e.id)?'unread':'')} key={e.id}><div className="tableHeader"><span className="eyebrow">{e.symbol} / {new Date(e.observed_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST</span><span className="pill">{read.includes(e.id)?'Read':'Unread'}</span></div><h3>{help.title}</h3><p>{e.pattern?.message||e.message}</p>{e.pattern&&<div className={e.kind==='CANDLE WATCH'?'candleWatch':'patternWatch'}><span className="patternBadge">{e.kind} / {e.pattern.minutes}m / {e.pattern.stage?.replaceAll('_',' ')}</span><h4>{e.pattern.title}</h4><p>{e.pattern.evidence?.join(' ')}</p><p><b>Watch next:</b> {e.pattern.next_check}</p>{e.pattern.invalidation&&<p><b>Invalidation:</b> {e.pattern.invalidation}</p>}<p>{e.pattern.cautions?.join(' ')}</p></div>}<>{e.level_watch&&<LevelReferences watch={e.level_watch}/>}</>{e.buying_watch&&<><p><b>Recorded option assessment: {e.buying_watch.signal}</b> / historical snapshot, not a current signal.</p><GreekReview review={e.buying_watch.greek_review}/></>}<RecordedAssessment view={e.market_view}/><div className="eventExplain"><div><b>Why it matters</b><p>{help.why}</p></div><div><b>Check next</b><p>{help.check}</p></div></div><div className="tableHeader"><small>{e.delivery==='telegram_sent'?'Sent to Telegram':'Recorded in dashboard'}</small><button onClick={()=>mark([e.id])} disabled={read.includes(e.id)}>Mark read</button></div></article>;})}</div>
 {!visible.length&&<div className="emptyState"><Bell size={28}/><h3>{items.length?'No alerts match these filters':'No qualifying changes recorded yet'}</h3><p>{items.length?'Try all indices or turn off Unread only.':'The monitor waits for a new confirmed change. It does not replay old setups when the app starts.'}</p></div>}
 <details><summary>Schedule, freshness and rules</summary><p>{state?.schedule||'Waiting for monitoring status.'} Most conditions have a ten-minute recording cooldown. Level watches record each new candle, with the separate 15-minute Telegram cooldown. The feed shows the latest 50 events from seven days. Delivery failures are not retried automatically.</p><ul>{Object.entries(state?.last_checked||{}).map(([symbol,time])=><li key={symbol}>{symbol}: checked {new Date(time).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST</li>)}</ul></details>
 </section></>;
}

export default React.memo(Notifications);
