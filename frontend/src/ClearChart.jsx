import React,{useEffect,useRef,useState} from 'react';
import {createChart,CandlestickSeries,LineSeries,createSeriesMarkers} from 'lightweight-charts';
import {chartEvents} from './chartEvents.mjs';
import {chartPreset,candleAt,compactMarkers,eventFamily,nearestReferences,readChartPreferences} from './clearChart.mjs';
import {pivotOverlays,revealDetails} from './technicalPresentation.mjs';
import {orderedZones} from './zonePresentation.mjs';
import {formatTimestamp as stamp,formatPrice} from './presentation.mjs';
import ChartEventDetails from './ChartEventDetails';
import ChartCandleDetails from './ChartCandleDetails';
import './clearChart.css';

const lineSpecs={ema20:['#ffd36b','EMA20'],ema50:['#9f97ff','EMA50'],ema30:['#4fdaa0','EMA30'],ema200:['#ff99aa','EMA200'],sma50:['#a8d480','SMA50'],sma22:['#ffa65c','SMA22'],sma33:['#d6dce4','SMA33'],bb_upper:['#69bdd1','BB upper'],bb_middle:['#69bdd1','BB middle'],bb_lower:['#69bdd1','BB lower'],supertrend:['#eea4dd','Supertrend'],vwap:['#fb8ed0','VWAP']};
const paneSpecs={RSI:[['rsi','#c59fff']],MACD:[['macd','#69bdd1'],['macd_signal','#ffd36b']],ADX:[['adx','#eeeeee'],['plus_di','#4fdaa0'],['minus_di','#ff7272']]};
const enabled=(key,o)=>key==='ema20'||key==='ema50'?o.ema:key==='ema30'?o.ema30:key==='ema200'?o.ema200:key==='sma50'?o.sma50:key.startsWith('sma')?o.sma:key.startsWith('bb_')?o.bollinger:o[key];
const settings=[['ema','EMA20/50'],['ema30','EMA30 (green)'],['ema200','EMA200 (pink trend filter)'],['sma50','SMA50 (EMA20/SMA50 comparison)'],['sma','SMA22/33'],['oscillator','RSI / ADX / DI and MACD panes'],['previous','Previous-day levels'],['opening','Opening range'],['zones','Supply / demand'],['nearest','Only nearest reference below / above'],['signals','Historical crossover markers'],['setups','Setup markers (5m)'],['labels','Overlay price labels and marker text'],['bollinger','Bollinger Bands (20,2)'],['supertrend','Supertrend (10,3)'],['pivots','Daily pivots: nearest references'],['allPivots','Show all pivot references (enable Daily pivots)'],['vwap','Session VWAP (options with complete volume only)']];
function referenceLevels(research,frame,overlays){
 const close=research.chart_bars?.[frame]?.at(-1)?.close;
 let levels=(research.levels||[]).filter(l=>Number.isFinite(l.price)&&(l.name.startsWith('Opening-range')?overlays.opening:overlays.previous));
 if(overlays.zones){const zones=orderedZones(research.zones,close);for(const kind of ['DEMAND','SUPPLY']){const zone=zones.find(z=>z.kind.includes(kind));if(zone)for(const price of [zone.low,zone.high])if(Number.isFinite(price))levels.push({price,kind:kind==='DEMAND'?'support':'resistance',name:kind==='DEMAND'?'Demand':'Supply'});}}
 if(overlays.pivots)levels.push(...pivotOverlays(research.daily_pivots,close,overlays.allPivots));
 return overlays.nearest?nearestReferences(levels,close):levels;
}

export default function ClearChart({research,symbol,usable=false}){
 const [preferences]=useState(readChartPreferences);
 const [overlays,setOverlays]=useState(preferences.overlays),[momentum,setMomentum]=useState(preferences.momentum),[compare,setCompare]=useState(preferences.compare);
 const [preset,setPreset]=useState(()=>JSON.stringify(preferences.overlays)===JSON.stringify(chartPreset('Clean'))?'Clean':'Custom'),[frame,setFrame]=useState('5'),[expanded,setExpanded]=useState(false);
 const [selection,setSelection]=useState(null),[eventId,setEventId]=useState(''),[family,setFamily]=useState('All events');
 const [clock,setClock]=useState(Date.now());
 const host=useRef(null),api=useRef(null),range=useRef(null),pendingRange=useRef(null),live=useRef(null);
 const bars=research.chart_bars?.[frame]||[];
 const draft=research.developing_candles?.[frame],draftAge=(clock-Date.parse(draft?.as_of))/1000;
 const developing=usable&&draft?.status==='DEVELOPING'&&draftAge>=0&&draftAge<=90&&clock<Date.parse(draft.closes_at)&&Date.parse(draft.bar.time)>Date.parse(bars.at(-1)?.time)?draft:null;
 const events=chartEvents(research,frame);
 if(frame==='5')for(const setup of research.setups||[]){
  const time=Date.parse(setup.changed_at)/1000-300;
  if(setup.state==='WATCHING'||!bars.some(b=>Date.parse(b.time)/1000===time))continue;
  events.push({id:`setup:${setup.id||setup.level_name}:${time}:${setup.state}`,time,known_at:(time+300)*1000,pane:'price',category:'SETUP',direction:'NEUTRAL',title:`${setup.level_name} / ${setup.state}`,description:'Latest recorded setup transition, not a full history of setup states.',evidence:[],cautions:['Current reference zones were not necessarily known at this candle.'],next:'Review the setup card for its recorded conditions.'});
 }
 events.sort((a,b)=>a.time-b.time);
 const chosenTime=selection?.symbol===symbol&&selection?.frame===frame?selection.time:null;
 const event=events.find(e=>e.id===eventId);
 const selectedTime=event?.time??chosenTime;
 const selectedBar=candleAt(research,frame,selectedTime);
 const latest=candleAt(research,frame,Date.parse(bars.at(-1)?.time)/1000);
 const inspected=selectedBar||latest;
 const candleEvents=events.filter(e=>e.time===inspected?.time);
 const filteredEvents=events.filter(e=>family==='All events'||eventFamily(e)===family);
 const panes=overlays.oscillator?(compare?['RSI','MACD','ADX']:[momentum]):[];
 const paneKey=panes.join(',');
 const references=referenceLevels(research,frame,overlays);
 live.current={research,frame,symbol,events};
 useEffect(()=>{const timer=setInterval(()=>setClock(Date.now()),10000);return()=>clearInterval(timer);},[]);
 useEffect(()=>{try{localStorage.setItem('index-desk-clear-chart-v1',JSON.stringify({overlays,momentum,compare}));}catch{}},[overlays,momentum,compare]);
 useEffect(()=>{if(!expanded)return;const previousOverflow=document.body.style.overflow;document.body.style.overflow='hidden';const key=e=>{if(e.key==='Escape')setExpanded(false);};document.addEventListener('keydown',key);return()=>{document.body.style.overflow=previousOverflow;document.removeEventListener('keydown',key);};},[expanded]);
 useEffect(()=>{setSelection(null);setEventId('');},[symbol,frame]);
 useEffect(()=>{
  const chart=createChart(host.current,{width:host.current.clientWidth,height:host.current.clientHeight,autoSize:false,handleScale:{mouseWheel:false,pinch:true},handleScroll:{vertTouchDrag:false,horzTouchDrag:true,mouseWheel:false},layout:{background:{color:'#0e1b26'},textColor:'#9db5c7',attributionLogo:true},grid:{vertLines:{color:'#183042'},horzLines:{color:'#183042'}},rightPriceScale:{minimumWidth:66},timeScale:{timeVisible:true,tickMarkFormatter:t=>new Date(t*1000).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false})},localization:{timeFormatter:t=>stamp(t*1000)}});
  const series=chart.addSeries(CandlestickSeries,{upColor:'#4fdaa0',downColor:'#ff7272',borderVisible:false,wickUpColor:'#4fdaa0',wickDownColor:'#ff7272'});
  const lines=Object.fromEntries(Object.entries(lineSpecs).map(([key,[color]])=>[key,chart.addSeries(LineSeries,{color,lineWidth:1,priceLineVisible:false,lastValueVisible:false,visible:false})]));
  const oscillators={};
  panes.forEach((name,index)=>{
   for(const [key,color] of paneSpecs[name])oscillators[key]=chart.addSeries(LineSeries,{color,lineWidth:1,priceLineVisible:false,lastValueVisible:true,autoscaleInfoProvider:base=>{if(name==='RSI'||name==='ADX')return {priceRange:{minValue:0,maxValue:100}};const info=base();return info?{...info,priceRange:{minValue:Math.min(0,info.priceRange.minValue),maxValue:Math.max(0,info.priceRange.maxValue)}}:null;}},index+1);
   const anchor=oscillators[paneSpecs[name][0][0]];
   if(name==='RSI'||name==='ADX')anchor.priceScale().applyOptions({scaleMargins:{top:0,bottom:0}});
   for(const price of name==='RSI'?[30,50,70]:name==='ADX'?[20,25]:[0])anchor.createPriceLine({price,color:'#708396',lineWidth:1,lineStyle:2,axisLabelVisible:false,title:''});
  });
  const markers=createSeriesMarkers(series,[]);
  const paneMarkers=Object.fromEntries(panes.map(name=>[name,createSeriesMarkers(oscillators[paneSpecs[name][0][0]],[])]));
  const select=param=>{
   if(typeof param.time!=='number')return;
   const ctx=live.current;
   if(!candleAt(ctx.research,ctx.frame,param.time))return;
   setSelection({symbol:ctx.symbol,frame:ctx.frame,time:param.time});setEventId('');
  };
  chart.subscribeCrosshairMove(select);chart.subscribeClick(select);
  chart.panes().forEach((pane,index)=>pane.setStretchFactor(index===0?2:1));
  api.current={chart,series,lines,oscillators,markers,paneMarkers,levels:[],fitted:false};
  // Preserve the logical window through responsive/expanded size changes.
  // Initial dimensions are synchronous so a newly recreated pane cannot fit at width zero.
  const resize=new ResizeObserver(()=>{const view=pendingRange.current?.symbol===symbol&&pendingRange.current?.frame===frame?pendingRange.current.value:chart.timeScale().getVisibleLogicalRange();chart.resize(host.current.clientWidth,host.current.clientHeight);if(view)chart.timeScale().setVisibleLogicalRange(view);});
  resize.observe(host.current);
  return()=>{resize.disconnect();const current=api.current;if(current?.fitted)range.current=pendingRange.current?.symbol===symbol&&pendingRange.current?.frame===frame?pendingRange.current:{symbol,frame,value:chart.timeScale().getVisibleLogicalRange()};api.current=null;chart.remove();};
 },[symbol,frame,paneKey]);
 useEffect(()=>{
  const current=api.current;if(!current)return;
  const visible=pendingRange.current?.symbol===symbol&&pendingRange.current?.frame===frame?pendingRange.current.value:current.fitted?current.chart.timeScale().getVisibleLogicalRange():range.current?.symbol===symbol&&range.current?.frame===frame?range.current.value:null;
  const data=bars.map(b=>({...b,time:Date.parse(b.time)/1000}));
  if(developing)data.push({...developing.bar,time:Date.parse(developing.bar.time)/1000,color:'#f1c875',wickColor:'#f1c875'});
  current.series.setData(data);
  for(const [key,line] of Object.entries(current.lines)){
   line.setData(key.startsWith('ema')?research.chart_emas?.[frame]?.[key.slice(3)]||[]:research.chart_technicals?.[frame]?.[key]||[]);
   line.applyOptions({visible:!!enabled(key,overlays)});
  }
  for(const [key,line] of Object.entries(current.oscillators))line.setData(research.chart_technicals?.[frame]?.[key]||[]);
  const levels=referenceLevels(research,frame,overlays);
  current.levels.forEach(line=>current.series.removePriceLine(line));
  current.levels=levels.map(l=>current.series.createPriceLine({price:l.price,color:l.kind==='support'?'#4fdaa0':l.kind==='resistance'?'#ff7272':'#7ca5ef',lineWidth:1,lineStyle:2,axisLabelVisible:overlays.labels,title:overlays.labels?(l.label||l.name||''):''}));
  const visibleEvents=events.filter(e=>(family==='All events'||eventFamily(e)===family)&&(e.category==='SETUP'?overlays.setups:overlays.signals));
  const activeEvent=events.find(e=>e.id===eventId);
  const priceMarkers=compactMarkers(visibleEvents.filter(e=>e.pane==='price'&&e.time!==activeEvent?.time),overlays.labels);
  if(activeEvent)priceMarkers.push({time:activeEvent.time,position:'aboveBar',shape:'circle',color:'#ffd36b',text:overlays.labels?activeEvent.title:''});
  current.markers.setMarkers(priceMarkers.sort((a,b)=>a.time-b.time));
  for(const [name,marker] of Object.entries(current.paneMarkers))marker.setMarkers(compactMarkers(visibleEvents.filter(e=>e.pane===name),overlays.labels));
  if(visible)current.chart.timeScale().setVisibleLogicalRange(visible);
  else if(bars.length)current.chart.timeScale().setVisibleLogicalRange({from:Math.max(0,bars.length-(host.current.clientWidth<600?35:70)),to:bars.length+2});
  current.fitted=bars.length>0;
 },[research,symbol,frame,overlays,paneKey,family,developing,eventId]);
 const setWindow=value=>{
  // Range commands paint on the next frame. Retain intent if a panel is rebuilt first.
  const intent={symbol,frame,value};pendingRange.current=intent;
  api.current?.chart.timeScale().setVisibleLogicalRange(value);
  requestAnimationFrame(()=>{if(pendingRange.current===intent)pendingRange.current=null;});
 };
 const latestView=()=>{setSelection(null);setEventId('');const count=bars.length;setWindow({from:Math.max(0,count-(host.current.clientWidth<600?35:70)),to:count+2});};
 const selectEvent=id=>{setEventId(id);const found=events.find(e=>e.id===id);if(!found)return;setSelection({symbol,frame,time:found.time});const index=bars.findIndex(b=>Date.parse(b.time)/1000===found.time);if(index>=0)setWindow({from:Math.max(0,index-15),to:index+15});};
 return <section className={'card researchCard chartCard clearChart'+(expanded?' chartExpanded':'')} aria-label="Price and indicator workspace">
  <div className="tableHeader"><h3>Price chart / {symbol}</h3><button type="button" aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)}>{expanded?'Close expanded chart':'Expand chart'}</button></div>
  <p className="chartStatus">{usable?'Completed-candle analysis':'Historical snapshot / live interpretation paused'} · {frame} min · {latest?`Latest close ${stamp((latest.time+Number(frame)*60)*1000)}`:'No completed candles'}</p>
  <div className="chartControls" aria-label="Chart timeframe and range">{['1','5','15'].map(v=><button key={v} aria-pressed={frame===v} onClick={()=>setFrame(v)}>{v} min</button>)}<button onClick={latestView}>Latest candles</button><button onClick={()=>{if(!bars.length)return;const day=t=>new Date(t).toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'});const first=bars.findIndex(b=>day(b.time)===day(bars.at(-1).time));setWindow({from:first,to:bars.length+2});}}>Full session</button><button onClick={()=>{setOverlays(chartPreset('Clean'));setPreset('Clean');setCompare(false);setMomentum('RSI');latestView();}}>Reset view</button></div>
  <div className="chartPresets" aria-label="Chart preset">{['Clean','Levels','Custom'].map(name=><button key={name} aria-pressed={preset===name} onClick={()=>{setPreset(name);if(name!=='Custom')setOverlays(chartPreset(name));else host.current?.closest('section')?.querySelector('.chartSettings')?.setAttribute('open','');}}>{name}</button>)}<small>Display preferences saved on this device.</small></div>
  <details className="chartSettings"><summary>Chart settings &amp; indicators</summary><div className="controls chartOverlays">{settings.map(([key,label])=><label key={key}><input type="checkbox" checked={overlays[key]} onChange={e=>{setPreset('Custom');setOverlays(old=>({...old,[key]:e.target.checked}));}}/>{label}</label>)}</div><small>Nearest references use the latest completed close. Current levels and zones are reference snapshots, not evidence of what was known historically.</small></details>
  {overlays.oscillator&&<div className="momentumControls"><div className="controls" aria-label="Momentum indicator">{['RSI','MACD','ADX'].map(name=><button key={name} aria-pressed={momentum===name&&!compare} onClick={()=>{setMomentum(name);setCompare(false);}}>{name==='ADX'?'ADX / DI':name}</button>)}<button aria-pressed={compare} onClick={()=>setCompare(v=>!v)}>Compare indicators</button></div><small>{compare?'Panels below price: RSI → MACD → ADX / DI.':`Panel below price: ${momentum==='ADX'?'ADX / DI':momentum}.`} Shared time, zoom and selected candle; each panel has its own scale.</small></div>}
  <div className="visibleChartLegend" aria-label="Visible price lines">{Object.entries(lineSpecs).filter(([key])=>enabled(key,overlays)).map(([key,[color,label]])=><span key={key}><i style={{background:color}}/>{label}</span>)}</div>
  <div className="paneCaption">Price{panes.length?` · below: ${panes.join(' / ')}`:''}</div>
  <div className="clearChartCanvas"><div className="chartHost" style={{height:330+panes.length*185}} ref={host}/>{panes.map((name,index)=><div key={name} className="chartPaneBadge" style={{top:(302+panes.length*185)*(2+index)/(2+panes.length)+6}}>{name==='ADX'?'ADX / DI':name}</div>)}</div>
  <div className="visibleReferenceLegend" aria-label="Plotted reference snapshots">{references.map((l,index)=><span key={index}>{l.label||l.name} <b>{formatPrice(l.price)}</b></span>)}{!references.length&&<span>No reference lines displayed.</span>}</div>
  <p className="chartGestureHint">Hover or touch and hold to inspect. Selection stays until you choose another candle or Return to latest. Swipe horizontally; pinch to zoom. Scroll vertically to move down the page.</p>
  {developing&&<aside className="developingCandle"><b>Developing {frame}m snapshot / {developing.shape}</b><p>{developing.completed_minutes} of {frame} completed minutes. Data through {stamp(developing.as_of)}; closes {stamp(developing.closes_at)}.</p><small>{developing.note} Yellow candle is incomplete; inspector uses completed candles.</small></aside>}
  <ChartCandleDetails bar={inspected} frame={frame} selected={!!selectedBar} overlays={overlays} usable={usable} onLatest={()=>{setSelection(null);setEventId('');}}/>
  <section className="selectedCandleEvents" aria-label="Events on inspected candle"><h4>Events on this candle ({candleEvents.length})</h4>{candleEvents.length?<div className="candleEventChoices">{candleEvents.map(e=><button key={e.id} aria-pressed={e.id===eventId} onClick={()=>selectEvent(e.id)}>{eventFamily(e)} · {e.title}</button>)}</div>:<p>No recorded event on this candle. This does not imply a trading signal.</p>}</section>
  <label className="chartEventFilter">Event type <select value={family} onChange={e=>{setFamily(e.target.value);setEventId('');}}>{['All events','Crossovers','Candle patterns','Indicator watches','Setup changes'].map(name=><option key={name}>{name}</option>)}</select></label>
  <ChartEventDetails events={filteredEvents} selected={eventId} onSelect={selectEvent}/>
  <details className="chartNotes"><summary>How to read this chart</summary><p>Start with price and nearby levels, then compare momentum and strength at the same completed candle. Conflicting readings mean mixed evidence. A candle pattern or cross alone is insufficient.</p><ul><li>EMA20 yellow / EMA50 purple: trend context; periods count candles of this timeframe.</li><li>RSI purple: 50 is a momentum reference; 30/70 do not guarantee reversals.</li><li>MACD cyan / signal yellow: compare the lines and zero reference.</li><li>ADX white: strength, not direction. +DI green / −DI red: directional pressure. 20/25 are reference thresholds.</li></ul><p>Historical event observations stay available even when their lines or markers are hidden. Historical annotations are not new alerts. Missing readings are unavailable, never zero. Current levels and zones are not historical evidence.</p><div className="levelLegend">{(research.levels||[]).map(l=><span key={l.name}>{l.name} <b>{formatPrice(l.price)}</b></span>)}</div><button type="button" onClick={()=>revealDetails(document.getElementById('technical-details'))}>Technical details &amp; explanations</button><p>VWAP requires complete observed traded volume and is unavailable on spot indices. Session view includes only returned provider candles. Timestamps use IST; candle times mark the start, observations are known at close. TradingView Lightweight Charts™ / <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">TradingView, Inc.</a> Copyright © 2025 TradingView, Inc.</p></details>
 </section>;
}
