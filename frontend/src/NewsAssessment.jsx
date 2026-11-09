import React from 'react';

export default function NewsAssessment({assessment,unavailable=false,historical=false}){
 if(!assessment)return null;
 const scored=!unavailable&&assessment.status==='current'&&Number.isFinite(assessment.urgency_score);
 return <div className="newsAssessment">
  <div className="newsTags"><span className="pill">{historical?'At discovery: ':'Attention: '}{scored?`${assessment.urgency} ${assessment.urgency_score}/100`:'Unscored'}</span><span>Source confidence: {assessment.source_confidence}</span><span>Direction confidence: {unavailable?'Unassessed':assessment.direction_confidence}</span></div>
  <p className="muted">{unavailable?'Fresh news assessment unavailable. ':''}Attention priority is not a probability or expected return.</p>
  <details><summary>Impact assessment and score reasons</summary>
   <p>{assessment.explanation}</p>
   <div className="newsTags">{assessment.indices?.map(index=><span key={index.symbol}>{index.symbol}: {scored?index.direction:'Mixed / unclear'}</span>)}</div>
   <p>Event stage: {assessment.stage}. {assessment.horizon}</p>
   {scored&&assessment.factors?.map((factor,i)=><p key={i}>{factor.reason}: {factor.points>0?'+':''}{factor.points}</p>)}
   {!scored&&<p>No fresh numeric score: {unavailable?'feed unavailable or older headline':assessment.status==='time_unverified'?'precise publication time unavailable':assessment.status==='stale'?'older or stale headline':'no supported current catalyst'}.</p>}
   <p className="muted">{assessment.limits}</p>
   {historical&&<p className="muted">This is the stored assessment when the alert was prepared, not a current market forecast.</p>}
  </details>
 </div>;
}
