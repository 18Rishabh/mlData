import React,{useEffect,useState} from 'react';
import {API,readJson} from './useDashboard';
export default function AuthStatus(){
 const [state,setState]=useState(null),[error,setError]=useState('');
 useEffect(()=>{
  let active=true,timer,controller;
  async function poll(){
   controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),10000);
   try{const value=await fetch(API+'/api/v1/auth/status',{signal:controller.signal}).then(readJson);if(active){setState(value);setError('');}}
   catch{if(active)setError('Authentication status unavailable. Restart the backend if you just updated the app.');}
   finally{clearTimeout(timeout);if(active)timer=setTimeout(poll,30000);}
  }
  poll();return()=>{active=false;clearTimeout(timer);controller?.abort();};
 },[]);
 return <section className="card"><h3>Broker authentication</h3>
 <strong>{error?'Authentication status unavailable':!state?'Checking authentication…':state.auto_renew_enabled?(state.renewal_owner?'Automatic renewal enabled':'Automatic renewal paused'):'Automatic renewal off'}</strong>
 <p className="muted">Token expiry: {state?.expires_at?new Date(state.expires_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Not available'}</p>
 {!error&&state?.renewal_due_at&&<p className="muted">Renewal eligible from: {new Date(state.renewal_due_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST. The server checks every minute.</p>}
 {(error||state?.error)&&<p className="error" role="alert">{error||state.error}</p>}
 <details><summary>Saved renewal history</summary><p>Historical attempts across restarts and manual token changes; these may concern an older token. Success records a broker rotation, not proof that today's token will renew.</p>{state?.renewal_history_error&&<p className="warning">{state.renewal_history_error}</p>}{state?.renewal_history?.length?<ul>{[...state.renewal_history].reverse().map((item,i)=><li key={i}>{new Date(item.at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST / {item.outcome}{item.http_status?` / HTTP ${item.http_status}`:''}{item.broker_code?` / ${item.broker_code}`:''}</li>)}</ul>:<p>No saved attempts yet. Earlier failures cannot be reconstructed from this history.</p>}</details>
 <details><summary>Renewal diagnostics</summary><p>Broker response: {state?.broker_status||'Unavailable'} / code {state?.broker_code||'Unavailable'}</p>{[['Last attempt',state?.last_attempt_at],['Next retry',state?.next_attempt_at],['Last successful rotation',state?.last_renewed_at]].map(([label,value])=><p key={label}>{label}: {value?new Date(value).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Not recorded'}</p>)}<p>Enabled does not mean renewal has succeeded. Only a recorded successful rotation confirms it.</p></details>
 <details><summary>How renewal works</summary><p>For active tokens generated in Dhan Web, set DHAN_AUTO_RENEW=true in your private .env and restart one backend instance. The server checks every minute and renews within two hours of expiry, including weekends. Replacement credentials are saved in private server storage.</p><p>Run renewal on only one machine. Renewal invalidates the previous token. Expired tokens need manual replacement. Failure alerts appear here and use Telegram when configured.</p></details></section>;
}
