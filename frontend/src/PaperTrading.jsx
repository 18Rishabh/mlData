import React,{useRef,useState} from 'react';
import PaperPlans from './PaperPlans.jsx';
import IndexStudy from './IndexStudy.jsx';
import {FileJson,Upload,ShieldCheck} from 'lucide-react';
import {readPaperFile} from './paperReport.mjs';
import {formatNumber,formatTimestamp} from './presentation.mjs';
function Metrics({items}){
 return <div className="pulse paperMetrics">{items.map(([name,value])=><div key={name}><span>{name}</span><strong>{value===null?'Unavailable':formatNumber(Number(value))}</strong></div>)}</div>;
}
export function PaperReport({report}){
 const daily=report.replay?.daily_pnl;
 return <div className="paperReport">
 <p className="warning">{report.data_kind==='SYNTHETIC'?'SYNTHETIC TEST DATA - not market performance':'IMPORTED RECORDED-DATA REPORT - provenance not independently verified'}</p>
 <Metrics items={[
 ['Closed trades',report.closed_trades],['Net P&L after supplied costs',report.net_pnl],
 ['Closed equity',report.ending_closed_equity],['Closed-trade drawdown',report.max_closed_trade_drawdown]]}/>
 {report.replay&&<details open><summary>Replay account state</summary>
 <Metrics items={[
 ['Cash (excludes open position)',report.replay.cash],['Realized P&L',report.replay.realized_pnl],['Evaluated events',report.replay.events]]}/>
 <p>{report.replay.open_position?'An open position remains. Cash is not total account equity; closed-trade results exclude this position.':'No open position remains.'}</p>
 {daily&&<><h4>Daily result: {daily.day}</h4><Metrics items={[
 ['Session baseline equity',daily.baseline_equity],['Equity at last risk evaluation',daily.equity],['Daily P&L at that evaluation',daily.net]]}/>
 {daily.net===null&&<p className="warning">Daily P&amp;L unavailable: the required closing baseline was not recorded. New entries are blocked for that session.</p>}
 <p>Evaluated at: {formatTimestamp(daily.as_of)}. For a carried position, the baseline is the previous supplied session's closing equity. The daily result includes the overnight gap. These are recorded evaluations, not live account values.</p></>}
 </details>}
 <details><summary>How to interpret these results</summary>
 <p>Net P&amp;L subtracts the costs supplied by the experiment. A positive result alone does not establish a reliable strategy.</p>
 <p>Closed-trade drawdown measures declines between completed trades. It does not measure losses while a trade is still open.</p>
 <p>A missing quote can leave a position open. Check this before comparing closed-trade profit with account equity.</p></details>
 <details><summary>Assumptions and limitations</summary>
 {Object.entries({strategy_version:'Strategy',entry_rule:'Entry',exit_rule:'Exit',contract_rule:'Option selection',cost_assumption:'Costs'}).map(([key,label])=>typeof report.experiment?.[key]==='string'?<p key={key}><strong>{label}:</strong> {report.experiment[key]}</p>:null)}
 <p>Imported figures are not independently recalculated here. Closed-trade totals exclude open-position and intratrade losses.</p>
 {report.limitations.map((text,i)=><p key={i}>{text}</p>)}</details>
 <details><summary>Closed trades ({report.curve.length})</summary>
 <div className="paperTrades">{report.curve.slice(0,200).map((trade,i)=><article key={i}>
 <strong className="paperTradeId">{trade.id}</strong><time>{formatTimestamp(trade.closed_at)}</time>
 <dl><div><dt>Net P&amp;L</dt><dd>{formatNumber(Number(trade.net_pnl))}</dd></div><div><dt>Closed equity</dt><dd>{formatNumber(Number(trade.closed_equity))}</dd></div></dl>
 </article>)}</div>
 {report.curve.length===0&&<p>No fully closed trades in this report.</p>}
 {report.curve.length>200&&<p>Showing the first 200 trades; totals cover the imported report.</p>}</details>
 </div>;
}
export default function PaperTrading(){
 const [report,setReport]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(false);
 const request=useRef(0);
 async function load(event){
 const id=++request.current,file=event.target.files?.[0];setReport(null);setError('');setLoading(Boolean(file));
 if(!file)return;
 try{const data=await readPaperFile(file);if(id===request.current)setReport(data);}
 catch(e){if(id===request.current)setError(e.message);}
 finally{if(id===request.current)setLoading(false);}
 }
 return <><div className="pageIntro"><span className="eyebrow">PAPER RESEARCH / NO ORDER PLACEMENT</span><h2>Paper Trading</h2><p>Review an offline experiment. This page does not start a strategy or connect to a trading account.</p></div>
 <section id="paper-import" className="card paperReport reportImport jumpTarget" tabIndex="-1"><div className="sectionTitle"><span className="sectionIcon"><FileJson size={22} aria-hidden="true"/></span><div><span className="eyebrow">STEP 01 / OPEN YOUR STUDY</span><h3>Open a paper report</h3></div></div><p>Choose an offline paper report or Indian index study JSON. The file is read in this browser and is not uploaded.</p>
 <label className="paperFile"><span><Upload size={17} aria-hidden="true"/> Report file</span><input type="file" accept=".json,application/json" onChange={load}/><small>JSON · Up to 2 MB · Choose a file from your device</small></label>
 <p className="importPrivacy"><ShieldCheck size={15} aria-hidden="true"/>Read on this device. No upload or trading account connection.</p>
 {error&&<p role="alert" className="warning">{error}</p>}
 <div role="status" aria-live="polite">{loading?'Reading report...':report?'Report loaded.':!error?'No report loaded. No recorded-market replay has been validated yet.':''}</div>
 <div id="paper-result" className="jumpTarget" tabIndex="-1">{report?(report.mode==='INDEX_STUDY'?<IndexStudy report={report}/>:<PaperReport report={report}/>):<div className="reportEmpty"><FileJson size={28} aria-hidden="true"/><h4>Your report will appear here</h4><p>First check its data source and coverage, then compare the measured outcomes.</p></div>}</div>
 </section><div id="paper-plans" className="jumpTarget" tabIndex="-1"><PaperPlans/></div></>;
}
