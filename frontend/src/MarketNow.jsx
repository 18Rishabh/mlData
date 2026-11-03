import React,{useEffect,useRef,useState} from 'react';
import {marketBrief,describeChanges,freshness} from './presentation.mjs';
const time=value=>new Date(value).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour12:false});

export function Freshness({quality,now}){
 return <div className="freshnessStrip">{[['Quote',quality?.quote_source_at,15],['Closed candle',quality?.candle_at,180],['Options received',quality?.chain_received_at,15]].map(([label,value,limit])=>{
  const state=freshness(value,now,limit);
  return <span key={label} className={state.fresh?'':'warning'}><b>{label}</b> {state.text}</span>;
 })}</div>;
}

export default function MarketNow({research,usable}){
 const brief=marketBrief(research,usable);
 return <section className="card marketNow"><span className="eyebrow">MARKET SUMMARY</span><h2>{brief.title}</h2><p className="summaryNext"><b>Watch next:</b> {brief.next}</p><p className="warning summaryCaution"><b>Caution:</b> {brief.concern}</p><details><summary>Why this view?</summary><p>{brief.text}</p><p>{brief.evidence}</p></details></section>;
}

export function WhatChanged({research,usable,symbol}){
 const previous=useRef(null),[events,setEvents]=useState([]);
 useEffect(()=>{
  if(!research)return;
  const current={research,usable};
  const changes=describeChanges(previous.current,current);
  previous.current=current;
  if(changes.length)setEvents(old=>[...changes.map((text,i)=>({text,at:Date.now(),id:Date.now()+'-'+i})),...old].slice(0,12));
 },[research,usable]);
 return <details className="card changes"><summary>What changed? {events.length?`(${events.length})`:''}</summary><p className="muted">{symbol}: changes observed while this view is open. Times show when this page noticed the change. History contains the recorded setup journal.</p>{events.length?<ol>{events.map(e=><li key={e.id}><time>{time(e.at)} IST</time> {e.text}</li>)}</ol>:<p>No changes observed yet. The first snapshot establishes a baseline.</p>}</details>;
}
