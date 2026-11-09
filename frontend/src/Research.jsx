import Chart from './ClearChart.jsx';
export {Chart};
import IndicatorSignals from './IndicatorSignals';
import TechnicalDetails from './TechnicalDetails';
import React, { useEffect, useState } from 'react';
import { API, readJson } from './useDashboard';
import SetupWatch from './SetupWatch';
import LiquidityZones from './LiquidityZones';
import LevelWatch from './LevelWatch';
import { trendMeaning,formatNumber,formatPrice,formatTimestamp } from './presentation.mjs';

const fmt=(value,digits=2)=>digits===2?formatPrice(value):formatNumber(value,digits);
const stamp=formatTimestamp;
function ResearchView({research,symbol,usable,guided,options}) {
  if(!research)return null;
  return <div className="researchLayout">
    <Chart research={research} symbol={symbol} usable={usable}/>
    <LevelWatch research={research} symbol={symbol} usable={usable}/>
    <IndicatorSignals research={research} usable={usable} frame="15"/>
    <LiquidityZones research={research} options={options} usable={usable}/>
    <div className="unifiedSetups"><SetupWatch setups={research.setups} research={research} usable={usable} symbol={symbol}/></div>
    <section className="card researchCard trendPanel"><h3>Trend at a glance</h3><p className="muted">{usable?'Read the timeframes together.':'Historical snapshot / live interpretation paused.'}</p><div className="trendCards">{research.frames.map(f=>{const view=trendMeaning(f,usable);return <article key={f.minutes} className="trendRow"><div className="trendRowHeading"><b>{f.minutes} min</b><span className={'pill '+view.tone}>{usable&&f.history_complete?f.direction.replaceAll('_',' '):view.title}</span></div><small>Closed {stamp(f.as_of)}</small><details><summary>Meaning &amp; values</summary><p>{guided?view.text:f.strength}</p><div className="miniMetrics"><span>RSI <b>{fmt(f.rsi14)}</b></span><span>ADX <b>{fmt(f.adx14)}</b></span><span>ATR <b>{fmt(f.atr14)}</b></span></div></details></article>;})}</div></section>
    <TechnicalDetails research={research} usable={usable}/>
  </div>;
}
export function OptionPositioning({research}) {
  if(!research)return null;
  const o=research.option_summary;
  return (
    <section className="card researchCard"><h3>Option positioning / previous-day comparison</h3><div className="pulse">{[['Put/call OI ratio',o.pcr],['ATM strike',o.atm_strike],['ATM CE IV %',o.atm_call_iv],['ATM PE IV %',o.atm_put_iv],['ATM straddle premium',o.atm_straddle],['PCR change',o.pcr_change],['Call OI change',o.ce_oi_change],['Put OI change',o.pe_oi_change]].map(([k,v])=><div key={k}><span>{k}</span><strong>{fmt(v)}</strong></div>)}</div><div className="tableWrap"><table><thead><tr><th>Side</th><th>Strike</th><th>OI change</th><th>Premium change</th><th>Observed combination</th></tr></thead><tbody>{o.leaders.map((l,i)=><tr key={i}><td>{l.side}</td><td>{fmt(l.strike,0)}</td><td>{fmt(l.oi_change,0)}</td><td>{fmt(l.premium_change)}</td><td>{l.quadrant}</td></tr>)}</tbody></table></div><p className="muted">OI changes do not identify who bought or wrote options. Straddle premium is not a predicted move.</p></section>
  );
}
function HistoryView({symbol}) {
  const [state,setState]=useState({data:null,error:''});
  useEffect(()=>{
    let active=true,timer,controller;
    setState({data:null,error:''});
    async function load(){
      controller=new AbortController();
      const timeout=setTimeout(()=>controller.abort(),45000);
      try{const data=await fetch(API+'/api/v1/history/'+symbol,{signal:controller.signal}).then(readJson);if(active)setState({data,error:''});}
      catch(e){if(active)setState(s=>({...s,error:e.name==='AbortError'?'History request timed out.':e.message}));}
      finally{clearTimeout(timeout);if(active)timer=setTimeout(load,60000);}
    }
    load();return()=>{active=false;clearTimeout(timer);controller?.abort();};
  },[symbol]);
  const data=state.data?.symbol===symbol?state.data:null;
  const lastClose=data?.days.at(-1)?.price?.close;
  const total=data?.baseline_close&&lastClose?(lastClose/data.baseline_close-1)*100:null;
  return <section className="card researchCard"><span className="eyebrow">HISTORY / {symbol}</span><h2>Recent sessions</h2><p className="muted">Seven completed trading sessions; today is excluded. Compare the completed sessions before it; option samples may use different strikes or expiries.</p>{state.error&&<p className="warning">{state.error}</p>}{!data?<p>Loading historical data...</p>:<>
    <p>{data.start_date} / {data.end_date} / Completed-session index return <b>{fmt(total)}%</b> / Baseline {data.baseline_date||'unavailable'} ({fmt(data.baseline_close)})</p>
    <div className="desktopOnly tableWrap"><table><caption>Historical options are rolling ATM samples. Strikes can change; compare their context, not as one constant contract. Seven completed trading sessions; today is excluded. Dates follow returned daily index bars.</caption><thead><tr>{['Date / coverage','Index close','Daily %','CE strike / OI / IV%','PE strike / OI / IV%','Option sample time (IST)','Recorded full-chain PCR'].map(t=><th key={t}>{t}</th>)}</tr></thead><tbody>{data.days.map(d=><tr key={d.date}><td>{d.date}<small className="block">{d.status}</small></td><td>{fmt(d.price?.close)}<small className="block">O {fmt(d.price?.open)}<br/>H {fmt(d.price?.high)} / L {fmt(d.price?.low)}</small></td><td>{fmt(d.close_change_pct)}</td><td>{fmt(d.call?.strike,0)} / {fmt(d.call?.oi,0)} / {fmt(d.call?.iv)}</td><td>{fmt(d.put?.strike,0)} / {fmt(d.put?.oi,0)} / {fmt(d.put?.iv)}</td><td>CE {stamp(d.call?.time)}<br/>PE {stamp(d.put?.time)}</td><td>{fmt(d.archived_chain?.pcr,3)}{d.archived_chain&&<small className="block">{d.archived_chain.expiry}<br/>{stamp(d.archived_chain.as_of)}</small>}</td></tr>)}</tbody></table></div>
    <div className="mobileOnly historyCards">{data.days.map(d=><article className="strikeCard" key={d.date}><div className="tableHeader"><b>{d.date}</b><span className={d.close_change_pct>=0?'up':'down'}>{fmt(d.close_change_pct)}%</span></div><div className="big">{fmt(d.price?.close)} <small>close</small></div><p className="muted">Open {fmt(d.price?.open)} / High {fmt(d.price?.high)} / Low {fmt(d.price?.low)}</p><details><summary>Option samples and recorded chain</summary>{[['Call',d.call],['Put',d.put]].map(([label,point])=><div key={label}><h4>{label} ATM sample</h4><p>Strike {fmt(point?.strike,0)} / OI {fmt(point?.oi,0)} / IV {fmt(point?.iv)}%</p><small>{stamp(point?.time)}</small></div>)}<p>Recorded chain PCR {fmt(d.archived_chain?.pcr,3)}</p><small>Recorded {stamp(d.archived_chain?.as_of)} / expiry {d.archived_chain?.expiry||'unavailable'}</small></details></article>)}</div>
    <p className="muted">{data.archive_comparison.message}</p>{data.archive_comparison.status==='recorded_dates_only'&&<p>Matched-strike archived OI change: CE {fmt(data.archive_comparison.ce_matched_oi_change,0)} / PE {fmt(data.archive_comparison.pe_matched_oi_change,0)} / {stamp(data.archive_comparison.from)} / {stamp(data.archive_comparison.to)}</p>}
    {data.issues.map(i=><p className="warning" key={i}>{i}</p>)}<details><summary>History coverage and definitions</summary>{data.notes.map(n=><p className="muted" key={n}>{n}</p>)}</details>
  </>}</section>;
}

export const Research = React.memo(ResearchView);
export const History = React.memo(HistoryView);
