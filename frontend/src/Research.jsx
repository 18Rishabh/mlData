import {chartEvents,eventMarkers} from './chartEvents.mjs';
import ChartEventDetails from './ChartEventDetails';
import IndicatorSignals from './IndicatorSignals';
import CandleInspector from './CandleInspector';
import {pivotOverlays,revealDetails} from './technicalPresentation.mjs';
import TechnicalDetails from './TechnicalDetails';
import React, { useEffect, useRef, useState } from 'react';
import { createChart, CandlestickSeries, LineSeries, createSeriesMarkers } from 'lightweight-charts';
import { API, readJson } from './useDashboard';
import SetupWatch from './SetupWatch';
import LiquidityZones from './LiquidityZones';
import LevelWatch from './LevelWatch';
import {orderedZones} from './zonePresentation.mjs';
import { trendMeaning,formatNumber,formatPrice,formatTimestamp } from './presentation.mjs';

const fmt=(value,digits=2)=>digits===2?formatPrice(value):formatNumber(value,digits);
const stamp=formatTimestamp;
export function Chart({research,symbol,usable=false}) {
  const [frame,setFrame]=useState('5');
  const [overlays,setOverlays]=useState({ema:true,previous:true,opening:true,zones:true,setups:true,labels:false,pivots:false,allPivots:false,bollinger:false,supertrend:false,ema30:false,sma:false,oscillator:true,signals:true,vwap:false,ema200:false,sma50:true});
  const [readout,setReadout]=useState(null);
  const [momentum,setMomentum]=useState('MACD'),[eventId,setEventId]=useState('');
  const eventRef=useRef([]);
  const events=chartEvents(research,frame).filter(e=>['PATTERN WATCH','CANDLE WATCH'].includes(e.category)?true:e.pane==='price'?(e.name==='EMA20 / SMA50'?overlays.ema&&overlays.sma50:e.name==='EMA20 / EMA30'?overlays.ema&&overlays.ema30:overlays.sma):overlays.oscillator&&e.pane===momentum);
  eventRef.current=events;

  const [clock,setClock]=useState(Date.now());
  useEffect(()=>{const timer=setInterval(()=>setClock(Date.now()),10000);return()=>clearInterval(timer);},[]);
  const draft=research.developing_candles?.[frame];
  const draftAge=(clock-Date.parse(draft?.as_of))/1000;
  const developing=usable&&draft?.status==='DEVELOPING'&&draftAge>=0&&draftAge<=90&&clock<Date.parse(draft.closes_at)&&Date.parse(draft.bar.time)>Date.parse(research.chart_bars[frame]?.at(-1)?.time)?draft:null;
  const host=useRef(null), api=useRef(null);
  useEffect(()=>{
    const chart=createChart(host.current,{autoSize:true,handleScale:{mouseWheel:false,pinch:true},handleScroll:{vertTouchDrag:false,horzTouchDrag:true,mouseWheel:false},layout:{background:{color:'#0e1b26'},textColor:'#9db5c7',attributionLogo:true},grid:{vertLines:{color:'#183042'},horzLines:{color:'#183042'}},timeScale:{timeVisible:true,tickMarkFormatter:(t,type)=>new Date(t*1000).toLocaleString('en-IN',type<=2?{timeZone:'Asia/Kolkata',day:'2-digit',month:'short'}:{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false})},localization:{timeFormatter:t=>stamp(t*1000)}});
    const series=chart.addSeries(CandlestickSeries,{upColor:'#4fdaa0',downColor:'#ff7272',borderVisible:false,wickUpColor:'#4fdaa0',wickDownColor:'#ff7272'});
    const ema20=chart.addSeries(LineSeries,{color:'#ffd36b',lineWidth:1,priceLineVisible:false,lastValueVisible:false});
    const ema30=chart.addSeries(LineSeries,{color:'#4fdaa0',lineWidth:1,priceLineVisible:false,lastValueVisible:false});
    const ema200=chart.addSeries(LineSeries,{color:'#ff99aa',lineWidth:2,priceLineVisible:false,lastValueVisible:false});
    const ema50=chart.addSeries(LineSeries,{color:'#9f97ff',lineWidth:1,priceLineVisible:false,lastValueVisible:false});
    const technical=Object.fromEntries([['bb_upper','#69bdd1'],['bb_middle','#69bdd1'],['bb_lower','#69bdd1'],['supertrend','#eea4dd'],['sma22','#ffa65c'],['sma33','#d6dce4'],['sma50','#a8d480'],['vwap','#fb8ed0']].map(([key,color])=>[key,chart.addSeries(LineSeries,{color,lineWidth:1,priceLineVisible:false,lastValueVisible:false,visible:false})]));
    const oscillators=overlays.oscillator?Object.fromEntries([['rsi','#c59fff',1],['adx','#eeeeee',1],['plus_di','#4fdaa0',1],['minus_di','#ff7272',1],['macd','#69bdd1',1],['macd_signal','#ffd36b',1]].map(([key,color,pane])=>[key,chart.addSeries(LineSeries,{color,lineWidth:1,priceLineVisible:false,lastValueVisible:true,visible:false},pane)])):{};
    const markers=createSeriesMarkers(series,[]);
    const lowerKey=momentum==='MACD'?'macd':momentum==='RSI'?'rsi':'adx';
    const lowerMarkers=oscillators[lowerKey]?createSeriesMarkers(oscillators[lowerKey],[]):null;
    chart.subscribeClick(param=>{const event=eventRef.current.find(e=>e.time===param.time);if(event)setEventId(event.id);});
    if(oscillators[lowerKey]){for(const price of momentum==='RSI'?[30,50,70]:momentum==='ADX'?[20,25]:[0])oscillators[lowerKey].createPriceLine({price,color:'#708396',lineWidth:1,lineStyle:2,axisLabelVisible:false,title:''});}
    setEventId('');
    chart.subscribeCrosshairMove(param=>{const bar=param.seriesData.get(series);setReadout(bar?{...bar,symbol,frame,ema20:param.seriesData.get(ema20)?.value,ema30:param.seriesData.get(ema30)?.value,ema50:param.seriesData.get(ema50)?.value}:null);});
    setReadout(null);
    api.current={chart,technical,oscillators,series,ema20,ema30,ema50,ema200,markers,lowerMarkers,lines:[],fitted:false};
    return()=>{api.current=null;chart.remove();};
  },[symbol,frame,overlays.oscillator,momentum]);
  useEffect(()=>{
    const current=api.current;if(!current)return;
    const visibleRange=current.fitted?current.chart.timeScale().getVisibleLogicalRange():null;
    const priceBars=(research.chart_bars[frame]||[]).map(b=>({time:Date.parse(b.time)/1000,open:b.open,high:b.high,low:b.low,close:b.close}));
    if(developing)priceBars.push({...developing.bar,time:Date.parse(developing.bar.time)/1000,color:'#f1c875',wickColor:'#f1c875',borderColor:'#f1c875'});
    current.series.setData(priceBars);
    current.ema20.setData(research.chart_emas?.[frame]?.['20']||[]);
    current.ema200.setData(research.chart_emas?.[frame]?.['200']||[]);
    current.ema200.applyOptions({visible:overlays.ema200});
    current.ema30.setData(research.chart_emas?.[frame]?.['30']||[]);
    current.ema30.applyOptions({visible:overlays.ema30});
    for(const [key,line] of Object.entries(current.oscillators)){line.setData(research.chart_technicals?.[frame]?.[key]||[]);line.applyOptions({visible:overlays.oscillator&&(momentum==='MACD'?key.startsWith('macd'):momentum==='RSI'?key==='rsi':['adx','plus_di','minus_di'].includes(key))});}
    current.ema50.setData(research.chart_emas?.[frame]?.['50']||[]);
    for(const [key,line] of Object.entries(current.technical)){
      line.setData(research.chart_technicals?.[frame]?.[key]||[]);
      line.applyOptions({visible:key==='vwap'?overlays.vwap:key==='supertrend'?overlays.supertrend:key==='sma50'?overlays.sma50:key.startsWith('sma')?overlays.sma:overlays.bollinger});
    }
    current.lines.forEach(l=>current.series.removePriceLine(l));
    current.ema20.applyOptions({visible:overlays.ema});
    current.ema50.applyOptions({visible:overlays.ema});
    const levels=research.levels.filter(l=>l.name.startsWith('Opening-range')?overlays.opening:overlays.previous);
    if(overlays.zones){const nearest=orderedZones(research.zones,research.chart_bars['5']?.at(-1)?.close);for(const kind of ['DEMAND','SUPPLY']){const z=nearest.find(z=>z.kind.includes(kind));if(z)for(const price of [z.low,z.high])levels.push({price,kind:kind==='DEMAND'?'support':'resistance',label:kind==='DEMAND'?'Demand':'Supply'});}}
    if(overlays.pivots)levels.push(...pivotOverlays(research.daily_pivots,research.chart_bars[frame]?.at(-1)?.close,overlays.allPivots));
    // A setup transition is known at the close; place it on the 5m candle that closed then.
    const bars=research.chart_bars[frame]||[];
    const markers=frame==='5'&&overlays.setups?(research.setups||[]).filter(s=>s.changed_at&&s.state!=='WATCHING').map(s=>({time:Date.parse(s.changed_at)/1000-300,position:s.direction==='UP'?'belowBar':'aboveBar',color:s.state==='INVALIDATED'?'#ff9a9f':'#6fddc8',shape:'circle',text:overlays.labels?s.level_name+' / '+s.state:''})).filter(m=>bars.some(b=>Date.parse(b.time)/1000===m.time)).sort((a,b)=>a.time-b.time):[];
    if(overlays.signals)markers.push(...eventMarkers(eventRef.current.filter(e=>e.pane==='price')));
    current.lowerMarkers?.setMarkers(overlays.signals?eventMarkers(eventRef.current.filter(e=>e.pane===momentum)):[]);
    current.markers.setMarkers(markers.sort((a,b)=>a.time-b.time));
    if(visibleRange)current.chart.timeScale().setVisibleLogicalRange(visibleRange);
    current.lines=levels.map(l=>current.series.createPriceLine({price:l.price,color:l.kind==='support'?'#4fdaa0':l.kind==='resistance'?'#ff7272':'#7ca5ef',lineWidth:1,lineStyle:2,axisLabelVisible:overlays.labels,title:overlays.labels?(l.label||l.name||""):""}));
    if(!current.fitted && research.chart_bars[frame]?.length){const count=research.chart_bars[frame].length;
      if(host.current.clientWidth<600){current.chart.timeScale().setVisibleLogicalRange({from:Math.max(0,count-50),to:count+2});}
      else{current.chart.timeScale().fitContent();}
      current.fitted=true;}
  },[research,frame,symbol,overlays,momentum,developing]);
  const last=research.chart_bars[frame]?.at(-1);
  const latest=last?{...last,time:Date.parse(last.time)/1000,ema30:research.chart_emas?.[frame]?.['30']?.find(p=>p.time===Date.parse(last.time)/1000)?.value,ema20:research.chart_emas?.[frame]?.['20']?.find(p=>p.time===Date.parse(last.time)/1000)?.value,ema50:research.chart_emas?.[frame]?.['50']?.find(p=>p.time===Date.parse(last.time)/1000)?.value}:null;
  const selected=readout?.symbol===symbol&&readout?.frame===frame?{...readout,developing:!!developing&&readout.time===Date.parse(developing.bar.time)/1000}:null;
  return <section className="card researchCard chartCard"><div className="tableHeader"><h3>Price chart / {symbol}</h3><div className="chartControls">{['1','5','15'].map(v=><button key={v} aria-pressed={frame===v} onClick={()=>setFrame(v)}>{v} min</button>)}<button onClick={()=>{const bars=research.chart_bars[frame]||[];if(!bars.length)return;const day=t=>new Date(t).toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'});const lastDay=day(bars.at(-1).time);const first=bars.findIndex(b=>day(b.time)===lastDay);api.current?.chart.timeScale().setVisibleLogicalRange({from:first,to:bars.length+2});}} title="Show all available candles from the latest session">Full session</button><button onClick={()=>{const count=research.chart_bars[frame]?.length||0;api.current?.chart.timeScale().setVisibleLogicalRange({from:Math.max(0,count-50),to:count+2});}}>Latest candles</button></div></div><details className="chartSettings"><summary>Chart settings &amp; indicators</summary><p className="muted">EMA means exponential moving average. The 20- and 50-candle lines help describe the trend; they do not predict the next move.</p><div className="controls chartOverlays">{[['ema','EMA20/50'],['ema30','EMA30 (green)'],['ema200','EMA200 (pink trend filter)'],['sma50','SMA50 (EMA20/SMA50 comparison)'],['sma','SMA22/33'],['vwap','Session VWAP (options with complete volume only)'],['oscillator','RSI / ADX / DI and MACD panes'],['signals','Historical crossover markers'],['bollinger','Bollinger Bands (20,2)'],['supertrend','Supertrend (10,3)'],['previous','Previous-day levels'],['opening','Opening range'],['zones','Supply / demand'],['setups','Setup markers (5m)'],['labels','Overlay price labels and marker text'],['pivots','Daily pivots: nearest references'],['allPivots','Show all pivot references (enable Daily pivots)']].map(([key,label])=><label key={key}><input type="checkbox" checked={overlays[key]} onChange={e=>setOverlays(old=>({...old,[key]:e.target.checked}))}/>{label}</label>)}</div></details><button type="button" onClick={()=>revealDetails(document.getElementById("technical-details"))}>Technical details &amp; explanations</button>{overlays.pivots&&<p className="muted">{research.daily_pivots?`Classic pivot reference snapshot / source ${research.daily_pivots.source_date}. Calendar coverage unverified. Lines extend across the chart for reference; they are not historical signals.`:"Daily pivot history unavailable."}</p>}<>{developing&&<aside className="developingCandle"><b>Developing {frame}m snapshot / {developing.shape}</b><p>{developing.completed_minutes} of {frame} completed minutes. Data through {stamp(developing.as_of)}; candle closes {stamp(developing.closes_at)}.</p><small>{developing.note}</small></aside>}</><CandleInspector bar={selected||latest} selected={Boolean(selected)} frame={frame} ema={overlays.ema} ema30={overlays.ema30}/>{overlays.oscillator&&<div className="momentumControls"><h3>Price above / momentum below</h3><div className="controls" aria-label="Momentum indicator">{['MACD','RSI','ADX'].map(name=><button key={name} aria-pressed={momentum===name} onClick={()=>setMomentum(name)}>{name}</button>)}</div><p>{momentum==='MACD'?'MACD (cyan) crossing its signal (yellow) describes a momentum shift.':momentum==='RSI'?'RSI (purple): above/below 50 indicates momentum bias; 30/70 are reference levels, not automatic reversals.':'ADX (white) measures strength, not direction. +DI green / minus DI red show directional pressure; 20/25 are strength references.'} The panes share time, zoom and candle selection.</p></div>}<p className="muted">Price lines: EMA20 yellow / SMA50 lime / EMA50 purple. Cross arrows mark completed candles.</p><div className="chartHost" style={overlays.oscillator?{height:600}:undefined} ref={host}/><ChartEventDetails events={events} selected={eventId} onSelect={id=>{setEventId(id);const e=events.find(x=>x.id===id);const index=(research.chart_bars[frame]||[]).findIndex(b=>Date.parse(b.time)/1000===e?.time);if(index>=0)api.current?.chart.timeScale().setVisibleLogicalRange({from:Math.max(0,index-20),to:index+20});}}/><details className="chartNotes"><summary>Chart guide &amp; reference notes</summary><small>Overlay labels are off by default; enable them in Chart settings. Reference prices are listed below. Zone lines show the nearest current recorded candidates; they were not known before their confirmation times. Markers show each setup's latest recorded state transition on the 5-minute chart. Session view includes only candles returned by the provider.</small>{!research.chart_bars[frame]?.length&&<p className="muted">No complete candles are available for this timeframe yet.</p>}<div className="levelLegend">{research.levels.map(l=><span key={l.name}>{l.name} <b>{fmt(l.price)}</b></span>)}</div><p className="muted">EMA20 yellow / EMA30 green / EMA50 purple. SMA22 orange / SMA33 grey. Optional panes: RSI purple, ADX white, +DI green, ?DI red; MACD cyan / signal yellow. VWAP uses typical-price candle volume and requires a complete observed session; unavailable on spot indices. Optional Bollinger lines cyan; Supertrend pink. Values are known at candle close, plotted on that candle. Minute bars refresh separately from quotes. Swipe horizontally to explore; pinch to zoom. Scroll vertically to move down the page. Timestamps use IST. TradingView Lightweight Charts&trade; / <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">TradingView, Inc.</a> Copyright (&#1089;) 2025 TradingView, Inc.</p></details></section>;
}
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
