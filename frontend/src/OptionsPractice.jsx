import React,{useEffect,useRef,useState} from 'react';
import {API,readJson} from './useDashboard';

const amount=value=>Number.isFinite(value)?new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(value):'Unavailable';

export default function OptionsPractice({config}){
 const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[accepted,setAccepted]=useState(false);
 const [symbol,setSymbol]=useState('NIFTY'),[side,setSide]=useState('CE'),[stop,setStop]=useState(102),[target,setTarget]=useState(156),[verified,setVerified]=useState(null);
 const lock=useRef(false);
 useEffect(()=>{const controller=new AbortController();fetch(API+'/api/v1/options-practice',{signal:controller.signal}).then(readJson).then(setData).catch(e=>{if(e.name!=='AbortError')setError('Practice account unavailable. Reload to check storage.');});return()=>controller.abort();},[]);
 const account=data?.account,state=account?.state,position=state?.position,pending=state?.pending,contract=position?.contract||pending?.contract;
 useEffect(()=>{if(contract){setSymbol(contract.symbol.replace(/^SYNTH-/,''));setSide(contract.side);setStop(position?.stop??pending?.risk?.stop);setTarget(position?.target??pending?.risk?.target);}},[contract?.security_id]);
 async function run(operation){
  if(lock.current)return;lock.current=true;setBusy(true);setVerified(null);
  try{
   const base=API+'/api/v1/options-practice';
   let response;
   if(operation==='reload'){response=await fetch(base).then(readJson);setData(response);}
   else if(operation==='export'){
    response=await fetch(base+'/export').then(readJson);
    if(response.verification?.verified!==true||response.report?.classification!=='SYNTHETIC_TEST')throw new Error('Invalid export');
    const url=URL.createObjectURL(new Blob([JSON.stringify(response.report,null,2)],{type:'application/json'}));
    const link=document.createElement('a');link.href=url;link.download='synthetic-options-practice.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);setVerified(response.verification);
   }else{
    const body=operation==='create'?{config,assumptions_accepted:accepted}:{request_id:crypto.randomUUID(),revision:account.revision,action:operation,symbol:contract?.symbol.replace(/^SYNTH-/,'')||symbol,side:contract?.side||side,stop,target,assumptions_accepted:accepted};
    response=await fetch(base+(operation==='create'?'/create':'/step'),{method:'POST',headers:{'Content-Type':'application/json','X-Desk-Paper':'1'},body:JSON.stringify(body)}).then(readJson);setData(response);
   }
   setError('');
  }catch(e){setError('Practice operation could not be confirmed. Reload before another step; an earlier request may have completed.');}
  finally{lock.current=false;setBusy(false);}
 }
 const disabled=busy||!accepted||Boolean(error)||!data;
 return <section className="ol-panel" aria-label="Persistent synthetic practice">
  <div className="ol-row"><h2>Persistent practice account</h2><span className="ol-capture-state">FABRICATED DATA</span></div>
  <p>Practice with virtual money and fixed sample prices. Each click advances a simulated clock by 3 seconds. This is separate from live index signals and the server paper account. Opening this page does not create an account or start trading.</p>
  <p className="ol-muted">One saved practice session, up to 256 steps. The sample lot size is 25 for every index; it is not an exchange lot rule. No automatic reset, real orders or background steps.</p>
  <button disabled={busy} onClick={()=>run('reload')}>Reload practice account</button>
  {error&&<p role="alert" className="ol-error">{error}</p>}
  {!data&&!error&&<p role="status">Loading practice account…</p>}
  <label className="ol-consent"><input type="checkbox" checked={accepted} disabled={busy} onChange={e=>setAccepted(e.target.checked)}/><span>I accept fabricated contracts, prices and illustrative costs for this saved practice session.</span></label>
  {!account&&data&&<><p>Creation saves the capital, risk limits and cost assumptions currently selected in Simulation setup above.</p><button className="ol-primary" disabled={disabled||!config} onClick={()=>run('create')}>Create synthetic practice account</button></>}
  {account&&<>
   <dl className="ol-facts"><div><dt>Recorded state (not live advice)</dt><dd>{account.summary.action}</dd></div><div><dt>Virtual cash</dt><dd>{amount(account.summary.cash)}</dd></div><div><dt>Realized result after illustrative costs</dt><dd>{amount(account.summary.realized_pnl)}</dd></div><div><dt>Remaining loss budget</dt><dd>{amount(account.summary.remaining_loss_budget)}</dd></div><div><dt>Saved steps</dt><dd>{account.revision} / {data.command_limit}</dd></div><div><dt>Simulated observation time</dt><dd>{account.summary.as_of||'No observations yet'}</dd></div></dl>
   <details><summary>Saved account assumptions</summary><dl className="ol-facts">{Object.entries(state.config).map(([key,value])=><div key={key}><dt>{key.replaceAll('_',' ')}</dt><dd>{value}</dd></div>)}</dl><p>Changing the scenario form above does not alter this account.</p></details>
   <div className="ol-form">
    <label>Practice index<select aria-label="Practice index" value={symbol} disabled={busy||!!contract} onChange={e=>setSymbol(e.target.value)}>{['NIFTY','BANKNIFTY','SENSEX'].map(s=><option key={s}>{s}</option>)}</select></label>
    <label>Practice option<select aria-label="Practice option" value={side} disabled={busy||!!contract} onChange={e=>setSide(e.target.value)}><option>CE</option><option>PE</option></select></label>
    <label>Sample premium stop<input type="number" value={stop} disabled={busy||!!contract} onChange={e=>setStop(e.target.value===''?'':Number(e.target.value))}/></label>
    <label>Sample premium target<input type="number" value={target} disabled={busy||!!contract} onChange={e=>setTarget(e.target.value===''?'':Number(e.target.value))}/></label>
   </div>
   <p>Normal sample bid/ask: ₹119/₹120. High-price sample: ₹160/₹161. Low-price sample: ₹80/₹81. Samples are fabricated and may not reach your chosen target or stop.</p>
   {contract&&<p><strong>{contract.symbol} {contract.side}</strong> · {pending?'Entry reserved; a later valid sample is needed.':`${position.quantity} units; entry ${amount(position.entry)}; mark ${amount(position.mark)}; stop ${amount(position.stop)}; target ${amount(position.target)}.`}</p>}
   {state.data_block&&<p className="ol-error">{state.data_block}</p>}
   {state.events.length>0&&<p role="status"><strong>Last practice step:</strong> {state.events.at(-1).text}</p>}
   <div className="practiceActions">
    <button disabled={disabled||!!contract||account.revision>=data.command_limit} onClick={()=>run('reserve')}>Reserve sample entry</button>
    {[['next','Next normal sample'],['target','High-price sample'],['stop','Low-price sample'],['missing','Missing bid sample'],['gap','Monitoring gap']].map(([action,label])=><button key={action} disabled={disabled||!contract||account.revision>=data.command_limit} onClick={()=>run(action)}>{label}</button>)}
    <button disabled={busy||Boolean(error)} onClick={()=>run('export')}>Verify and download history</button>
   </div>
   {verified&&<p role="status">Replay verified {verified.commands_verified} steps. This checks reproducibility, not market authenticity or profitability.</p>}
   <details><summary>Recent practice events ({state.events.length})</summary><ol className="ol-journal">{state.events.slice(-12).map((event,i)=><li key={i}><strong>{event.kind}</strong><span>{event.at}</span><p>{event.text}</p></li>)}</ol></details>
   <details><summary>Closed virtual trades ({state.closed.length})</summary>{state.closed.length===0?<p>No closed virtual trades.</p>:state.closed.map((trade,i)=><p key={i}>{trade.contract.symbol} {trade.contract.side}: {trade.reason}; entry {amount(trade.entry)}, exit {amount(trade.exit)}, net {amount(trade.pnl)}.</p>)}</details>
  </>}
 </section>;
}
