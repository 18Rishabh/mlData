import React from 'react';
import {formatTimestamp,freshness} from './presentation.mjs';
import {decisionWorkspace,decisionReasons} from './decisionWorkspace.mjs';
import {planLines} from './watchPlan.mjs';

function observedTime(value,now) {
 const formatted=formatTimestamp(value);
 return formatted==='Unverified'?formatted:`${formatted} (${freshness(value,now,15).text})`;
}

// This is a product readiness statement, not a direction derived from prices.
export default function DecisionSummary({usable,quality,symbol,now,status,decision}) {
 const model=decisionWorkspace(decision,symbol,usable,now);
 const state=model.state;
 return <section className="card decisionSummary" aria-labelledby="decision-summary-title">
  <span className="eyebrow">{symbol || 'Selected index'} / OPTIONS READINESS</span>
  <h2 id="decision-summary-title">{state}</h2>
  {decision?.market_session&&decision.market_session.open===false&&<p className="decisionSession"><strong>Market status:</strong> {decision.market_session.label}</p>}
  {decision?.expiry_caution&&<p className="decisionCaution"><strong>⚠️ </strong>{decision.expiry_caution.text}</p>}
  {(()=>{const lines=planLines(decision?.watch_plan);return lines&&<div className="watchPlan" aria-label="Watch plan"><strong>{decision.watch_plan.side} WATCH · review only</strong><ul><li>{lines.trigger}</li><li>{lines.cancel}</li><li>{lines.next}</li><li>{lines.breakEven}</li>{decision.watch_plan.cautions?.map(c=><li key={c}><b>Caution:</b> {c}</li>)}</ul><small>Index levels, not option-premium stops or targets.</small></div>;})()}
  <p>{model.available?'Market context is available. A market-qualified CE/PE risk plan is not available.':'Live interpretation is paused: fresh, complete inputs are unavailable.'}</p>
  {!model.available&&<p><strong>Data status:</strong> {status || 'Decision inputs unverified'}</p>}
  <p><strong>Next:</strong> {model.available?'Review closed candles; wait for a qualified options plan.':'Wait for fresh, complete decision inputs before using this watch as live.'}</p>
  <p className="decisionSummaryRisk"><strong>Risk:</strong> A market-qualified CE/PE risk plan is not available. Entry stop, size and costs are not qualified.</p>
  <div className="decisionEvidenceGrid">
   <div><span className="eyebrow">TECHNICAL WATCH</span><strong>{model.watch}</strong><small>Research only; no buy instruction</small></div>
   <div><span className="eyebrow">BULLISH / BEARISH</span><strong>{model.scores?`${model.scores.bullish_score} / ${model.scores.bearish_score}`:'Unavailable'}</strong><small>{model.scores?`${model.scores.coverage}/100 evidence coverage`:'Fresh evidence required'}</small></div>
   <div><span className="eyebrow">NEWS SENTIMENT</span><strong>Context only</strong><small>Not included in the score</small></div>
  </div>
  <dl className="decisionRiskGrid"><div><dt>Entry premium</dt><dd>Not qualified</dd></div><div><dt>Stop loss</dt><dd>Not qualified</dd></div><div><dt>Targets</dt><dd>Not qualified</dd></div><div><dt>Position / HOLD / EXIT</dt><dd>Unverified position</dd></div></dl>
  <details><summary>Why this is blocked and how to read it</summary>
   <p>Technical scores describe agreement in closed candles, not a chance of profit. Missing evidence is not counted as neutral or scaled up. A CE/PE watch cannot override trade eligibility.</p>
   <p>HOLD and SELL/EXIT require a recorded long-option position. SELL means closing that position, not opening a short option.</p>
   {model.reasons.length>0?<ul>{model.reasons.map((reason,i)=><li key={`${reason}-${i}`}>{decisionReasons[reason]||'An additional qualification check is incomplete.'}</li>)}</ul>:<p>A current decision record is unavailable. Wait for a compatible server response.</p>}
   {model.decisionId&&<p className="decisionIdentity">Decision reference: {model.decisionId}</p>}
  </details>
  <p className="muted">Quote source: {observedTime(quality?.quote_source_at,now)} · Option chain received: {observedTime(quality?.chain_received_at,now)}. Receipt time is not exchange time.</p>
 </section>;
}
