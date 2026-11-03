import React from 'react';
import OptionWatch from './OptionWatch';
import {formatPrice,formatTimestamp} from './presentation.mjs';
const directionName=d=>d==='UP'?'Bullish':d==='DOWN'?'Bearish':d==null?'Unavailable':'Mixed';
const tone=d=>d==='UP'?'bull':d==='DOWN'?'bear':'mixed';
export function RecordedAssessment({view}){
 if(view?.status!=='READY')return null;
 return <details className="marketAssessment"><summary>At alert time: {directionName(view.direction)} / {view.phase}</summary><p>Historical assessment, not the current market view.</p><p>Bullish {view.bullish_score}/100 · Bearish {view.bearish_score}/100 · Coverage {view.coverage}/100</p><p>{view.confidence} evidence confidence; not a success probability.</p><h4>Supporting</h4><ul>{view.supporting?.map((s,i)=><li key={i}>{s}</li>)}</ul><h4>Against / missing</h4><ul>{[...(view.opposing||[]),...(view.missing||[])].map((s,i)=><li key={i}>{s}</li>)}</ul><p>{view.invalidation}</p><OptionWatch watch={view.option_watch}/></details>;
}
export default function MarketAssessment({view,usable,now=Date.now()}){
 const age=(now-Date.parse(view?.as_of))/1000;
 const ready=usable&&view?.status==='READY'&&age>=0&&age<=90;
 if(!ready)return <section className="card marketAssessment" aria-label="Broader market assessment"><h2>Broader market view paused</h2><p>Fresh quotes and complete closed candles are required. Scores and paths are withheld.</p></section>;
 return <section className={`card marketAssessment ${tone(view.direction)}`} aria-label="Broader market assessment">
  <span className="eyebrow">BROADER MARKET / CLOSED-CANDLE EVIDENCE</span>
  <div className="assessmentHeading"><h2>{directionName(view.direction)} <small>{view.phase}</small></h2><span className="assessmentConfidence">{view.confidence} evidence confidence</span></div>
  <p className="muted">Updated {formatTimestamp(view.as_of)}. {view.note}</p>
  {view.signal_quality&&<div className="signalQuality" aria-label="Signal quality"><h3 className={`pill ${view.signal_quality.tone}`}>{view.signal_quality.label}</h3><div className="assessmentColumns">{view.signal_quality.checks.map(c=><div key={c.label}><b>{c.label}</b><p>{c.text}</p></div>)}</div><p className="muted">{view.signal_quality.note}</p></div>}
  <div className="assessmentScores">{[['Bullish',view.bullish_score,'bull'],['Bearish',view.bearish_score,'bear'],['Data coverage',view.coverage,'mixed']].map(([name,value,color])=><div key={name} className={color}><span>{name}</span><strong>{value}<small> / 100</small></strong><meter min="0" max="100" value={value} aria-label={`${name} score`}/></div>)}</div>
  <p>Confidence describes evidence agreement, <b>not a success probability</b>. Missing groups do not inflate the score.</p>
  <OptionWatch watch={view.option_watch}/>
  <div className="assessmentColumns">{[['Supporting this view','supporting'],['Against / caution','opposing']].map(([label,key])=><div key={key}><h3>{label}</h3><ul>{(view[key]?.length?view[key].slice(0,2):['None identified']).map((text,i)=><li key={i}>{text}</li>)}</ul>{view[key]?.length>2&&<small>{view[key].length-2} more in the input details below.</small>}</div>)}</div>
  {!!view.missing?.length&&<p className="warning">Missing: {view.components?.filter(c=>c.direction==null).map(c=>c.label).join(', ')}. Coverage {view.coverage}/100.</p>}
  <div className="assessmentColumns">{[['Support / demand','support'],['Resistance / supply','resistance']].map(([label,key])=><div key={key}><h3>{label}</h3><strong>{view[key]?`${formatPrice(view[key].low)} – ${formatPrice(view[key].high)}`:'Unavailable'}</strong><p>{view[key]?.label||'No verified reference in this direction'}</p></div>)}</div>
  <h3>What to watch next</h3><div className="assessmentColumns">{view.paths?.map(path=><div key={path.minutes}><b>{path.minutes}-minute view</b><p>{path.text}</p></div>)}</div><p className="warning">{view.invalidation}</p>
  <details><summary>How much does each input support it?</summary><div className="assessmentInputs">{view.components?.map(c=><div key={c.label} className={tone(c.direction)}><b>{c.label}</b><span>{directionName(c.direction)} · {c.direction==='UP'||c.direction==='DOWN'?c.weight:0}/{c.weight} points</span><p>{c.detail}</p><small>{formatTimestamp(c.as_of)}</small></div>)}</div>
  <h3>Indicator detail</h3><ul>{view.indicator_context?.map(t=><li key={t}>{t}</li>)}</ul><h3>Options positioning / context only</h3><p>Expiry {view.positioning?.expiry} · PCR {view.positioning?.pcr??'Unavailable'}</p><p>Call OI change {view.positioning?.call_oi_change??'Unavailable'} · Put OI change {view.positioning?.put_oi_change??'Unavailable'}</p><p>Call OI peak {formatPrice(view.positioning?.call_oi_peak)} · Put OI peak {formatPrice(view.positioning?.put_oi_peak)}</p><p>{view.positioning?.note}</p><p>Receipt {formatTimestamp(view.positioning?.received_at)} · Exchange time {formatTimestamp(view.positioning?.source_at)}</p><p>{view.daily_context}</p><ul>{view.limitations?.map(t=><li key={t}>{t}</li>)}</ul>
  <h3>All supporting and conflicting evidence</h3><ul>{[...(view.supporting||[]),...(view.opposing||[]),...(view.missing||[])].map((t,i)=><li key={i}>{t}</li>)}</ul></details><p className="muted">Early watches use completed 1m candles. 5m and 15m closes can change the assessment; Telegram reports observed changes, with the existing cooldown.</p>
 </section>;
}
