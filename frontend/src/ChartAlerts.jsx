import React,{useEffect,useRef,useState} from 'react';
import {createChart,CandlestickSeries,LineSeries} from 'lightweight-charts';
import {API,readJson} from './useDashboard';
import {formatPrice,formatTimestamp} from './presentation.mjs';
import './chartAlerts.css';

export function ChartExplanation({data}){
 if(!data)return null;
 const e=data.explanation||{};
 return <section id="chart-explanation" className="card jumpTarget" tabIndex="-1"><h2>{e.title||'What the chart is saying'}</h2><p>{e.timing}</p><p><b>Trend: </b>{e.trend}</p><p><b>Levels: </b>{e.levels}</p><p><b>Demand / supply: </b>{e.zones}</p><p className="warning">{e.risk}</p><p className="muted">This interactive view supports chart zoom and pan inside the Telegram Mini App. It loads the latest available data, which may differ from the original alert: compare timestamps.</p></section>;
}

function LevelList({data}){
 const map=data.level_map||{};
 return <div className="alertLevelGrid">{[['Next above close',map.above,'R'],['Next below close',map.below,'S'],['Major / daily context',map.major,'']].map(([title,rows,prefix])=><article key={title}><h3>{title}</h3>{rows?.length?rows.map((r,i)=><div key={r.label+r.price}><b>{prefix?prefix+(i+1)+' / ':''}{r.low!=null?`${formatPrice(r.low)}–${formatPrice(r.high)}`:formatPrice(r.price)}</b><span>{r.label}</span><small>{r.classification==='round_reference'?'Unconfirmed round watch':r.classification==='calculated_pivot'?'Calculated pivot; not tested strength':r.basis}</small></div>):<p>Unavailable in the supplied evidence.</p>}</article>)}</div>;
}

export function InteractiveChart({data,layout,zoom,expanded,textSize=16}){
 const host=useRef(null),api=useRef(null);
 const [visible,setVisible]=useState(null),[windowInfo,setWindowInfo]=useState(null),[selected,setSelected]=useState(data?.bars.length-1);
 useEffect(()=>setSelected(data?.bars.length-1),[data]);
 useEffect(()=>{api.current?.chart.applyOptions({layout:{fontSize:Math.max(11,Math.min(14,textSize-3))}});},[textSize]);
 useEffect(()=>{
  if(!host.current||!data)return;
  const chart=createChart(host.current,{width:host.current.clientWidth,height:host.current.clientHeight,layout:{background:{color:'#0c1d2b'},textColor:'#b3c9d9',attributionLogo:true},grid:{vertLines:{color:'#193243'},horzLines:{color:'#193243'}},handleScale:{mouseWheel:true,pinch:true},handleScroll:{horzTouchDrag:true,vertTouchDrag:false},timeScale:{timeVisible:true,tickMarkFormatter:t=>new Date(t*1000).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit'})},localization:{timeFormatter:t=>formatTimestamp(t*1000)}});
  const candles=chart.addSeries(CandlestickSeries,{upColor:'#55d8b0',downColor:'#ff7b85',borderVisible:false,wickUpColor:'#55d8b0',wickDownColor:'#ff7b85',autoscaleInfoProvider:base=>{const info=base();if(!info||layout==='clean')return info;const map=data.level_map||{},prices=[...(map.above||[]),...(map.below||[]),...(map.major||[])].map(r=>r.price).filter(Number.isFinite);return {...info,priceRange:{minValue:Math.min(info.priceRange.minValue,...prices),maxValue:Math.max(info.priceRange.maxValue,...prices)}};}});
  const bars=data.bars.map(b=>({...b,time:Date.parse(b.at||b.time)/1000}));candles.setData(bars);
  if(layout==='full')for(const [name,color] of [['DEMA10','#f3d565'],['DEMA20','#75c8ff'],['DEMA50','#c794ff']]){
   const line=chart.addSeries(LineSeries,{color,lineWidth:2,priceLineVisible:false,lastValueVisible:false,title:name});
   line.setData(bars.flatMap((b,i)=>data.lines[name]?.[i]!=null?[{time:b.time,value:data.lines[name][i]}]:[]));
  }
  if(layout!=='clean'){
   const map=data.level_map||{},levels=[...(map.above||[]),...(map.below||[]),...(map.major||[])],seen=new Set();
   for(const r of levels){if(seen.has(r.price))continue;seen.add(r.price);const above=(map.above||[]).indexOf(r),below=(map.below||[]).indexOf(r),label=above>=0?'R'+(above+1):below>=0?'S'+(below+1):'Daily';candles.createPriceLine({price:r.price,color:r.classification==='round_reference'?'#e6b967':r.side==='support'?'#55d8b0':'#ff7b85',lineWidth:1,lineStyle:r.classification==='round_reference'?1:2,axisLabelVisible:true,title:label});}
   for(const z of data.zones||[])for(const [edge,price] of [['low',z.low],['high',z.high]])candles.createPriceLine({price,color:z.kind==='DEMAND CANDIDATE'?'#437f73':'#9e5e66',lineWidth:1,lineStyle:1,axisLabelVisible:false,title:(z.kind==='DEMAND CANDIDATE'?'Demand ':'Supply ')+edge});
  }
  chart.timeScale().fitContent();if(zoom==='near')chart.timeScale().setVisibleLogicalRange({from:Math.max(0,bars.length-24),to:bars.length+2});
  const report=r=>{if(!r)return;setVisible(Math.round(r.to-r.from));const shown=bars.slice(Math.max(0,Math.ceil(r.from)),Math.min(bars.length,Math.floor(r.to)+1));setWindowInfo(shown.length?{count:shown.length,first:shown[0].time*1000,last:shown.at(-1).time*1000,low:Math.min(...shown.map(b=>b.low)),high:Math.max(...shown.map(b=>b.high))}:null);};chart.timeScale().subscribeVisibleLogicalRangeChange(report);report(chart.timeScale().getVisibleLogicalRange());
  const inspect=p=>{if(p.time==null)return;const index=bars.findIndex(b=>b.time===p.time);if(index>=0)setSelected(index);};chart.subscribeCrosshairMove(inspect);chart.subscribeClick(inspect);
  chart.applyOptions({layout:{fontSize:Math.max(11,Math.min(14,textSize-3))}});
  const element=host.current;let active=true;
  const resize=new ResizeObserver(()=>{if(active)chart.resize(element.clientWidth,element.clientHeight);});resize.observe(element);
  api.current={chart,count:bars.length};
  return()=>{active=false;resize.disconnect();api.current=null;chart.remove();};
 },[data,layout,zoom]);
 function scale(factor){const a=api.current;if(!a)return;const r=a.chart.timeScale().getVisibleLogicalRange();if(!r)return;const span=Math.max(6,Math.min(a.count*1.5,(r.to-r.from)*factor));a.chart.timeScale().setVisibleLogicalRange({from:r.to-span,to:r.to});}
 return <><div className="alertChartZoom" aria-label="Chart zoom controls"><button onClick={()=>scale(.65)}>Zoom in +</button><button onClick={()=>scale(1.5)}>Zoom out −</button><button onClick={()=>api.current?.chart.timeScale().fitContent()}>Reset chart</button><span>Drag to pan. Pinch or use the mouse wheel to zoom.</span><output aria-label="Visible candle window" aria-live="polite">{visible!=null?`Approx. ${visible} candle slots`:'Preparing chart'}</output></div><div ref={host} className={'alertChartCanvas '+(expanded?'expandedCanvas':'')} role="img" aria-label="Interactive closed-candle chart"/>
 <p className="chartWindowText" aria-label="Visible candle summary">{windowInfo?`${windowInfo.count} visible candles / ${formatTimestamp(windowInfo.first)} to ${formatTimestamp(windowInfo.last)} / Candle low ${formatPrice(windowInfo.low)} / high ${formatPrice(windowInfo.high)}`:'No candles in this window. Reset the chart to return.'}</p>
 <section className="chartCandleReading" aria-label="Selected candle readings"><h3>Candle readings</h3><p>Tap or point at a candle, or select its opening time below. These readings follow the selected candle; the level ladder remains context at the chart as-of time.</p><label>Candle opening time<select aria-label="Inspect candle" value={selected} onChange={e=>setSelected(Number(e.target.value))}>{data.bars.map((b,i)=><option key={b.at||b.time} value={i}>{formatTimestamp(b.at||b.time)}</option>)}</select></label>{data.bars[selected]&&<div className="chartCandleValues" aria-label="Selected candle values"><p><b>{formatTimestamp(data.bars[selected].at||data.bars[selected].time)}</b> / {data.minutes}m candle</p><p>{['open','high','low','close'].map(k=><span key={k}>{k[0].toUpperCase()+k.slice(1)} <b>{formatPrice(data.bars[selected][k])}</b> </span>)}</p><p>{['DEMA10','DEMA20','DEMA50'].map(k=><span key={k}>{k} <b>{data.lines[k]?.[selected]==null?'Unavailable':formatPrice(data.lines[k][selected])}</b> </span>)}</p></div>}</section></>;
}

export default function ChartAlerts({symbol='NIFTY'}){
 const query=new URLSearchParams(typeof window==='undefined'?'':window.location.search);
 const [minutes,setMinutes]=useState(query.get('tf')==='15'?15:5),[layout,setLayout]=useState(['clean','levels','full'].includes(query.get('layout'))?query.get('layout'):'levels'),[zoom,setZoom]=useState(query.get('zoom')==='near'?'near':'session');
 const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[refresh,setRefresh]=useState(0),[expanded,setExpanded]=useState(false);
 const [textSize,setTextSize]=useState(()=>{try{const n=Number(localStorage.getItem('desk-chart-text-size'));return [14,16,18,20,22].includes(n)?n:16;}catch{return 16;}});
 function resizeText(n){const value=Math.max(14,Math.min(22,n));setTextSize(value);try{localStorage.setItem('desk-chart-text-size',String(value));}catch{}}
 useEffect(()=>{const controller=new AbortController();setData(null);setBusy(true);setError('');fetch(`${API}/api/v1/chart-bot/data/${symbol}?minutes=${minutes}&review=true`,{signal:controller.signal}).then(readJson).then(value=>{if(!controller.signal.aborted)setData(value);}).catch(e=>{if(!controller.signal.aborted)setError(e.message);}).finally(()=>{if(!controller.signal.aborted)setBusy(false);});return()=>controller.abort();},[symbol,minutes,refresh]);
 useEffect(()=>{if(!expanded)return;const previous=document.body.style.overflow;document.body.style.overflow='hidden';const key=e=>{if(e.key==='Escape')setExpanded(false);};document.addEventListener('keydown',key);return()=>{document.body.style.overflow=previous;document.removeEventListener('keydown',key);};},[expanded]);
 return <div className="chartAdjustableText" style={{'--chart-copy-size':textSize+'px'}}><section id="chart-controls" className="card jumpTarget" tabIndex="-1"><h2>Choose a clear view</h2><div className="chartTextControls" role="group" aria-label="Reading text size"><span>Text size</span><button aria-label="Smaller chart text" disabled={textSize<=14} onClick={()=>resizeText(textSize-2)}>A-</button><output aria-label="Chart text size">{textSize}px</output><button aria-label="Larger chart text" disabled={textSize>=22} onClick={()=>resizeText(textSize+2)}>A+</button></div><p>View options change presentation only. No Telegram messages or orders are sent.</p><div className="alertChartToolbar"><label>Timeframe<select aria-label="Chart timeframe" value={minutes} onChange={e=>setMinutes(Number(e.target.value))}><option value={5}>5 minutes</option><option value={15}>15 minutes</option></select></label><div role="group" aria-label="Chart layout">{[['clean','Clean'],['levels','Levels'],['full','Full + DEMA']].map(([key,title])=><button key={key} aria-pressed={layout===key} onClick={()=>setLayout(key)}>{title}</button>)}</div><button disabled={busy} onClick={()=>setRefresh(v=>v+1)}>Refresh chart data</button></div><p className="muted">Clean shows candles. Levels adds horizontal references and zone boundaries. Full adds DEMA10/20/50. Zone and next-level lines summarise evidence at the displayed as-of time; they were not necessarily known at each earlier candle.</p></section>
 {error&&<p className="warning" role="alert">{error}</p>}{busy&&<p role="status">Loading chart evidence…</p>}
 {!data&&<><section id="chart-display" className="card jumpTarget" tabIndex="-1"><h2>Chart unavailable</h2><p>{busy?'Chart data is loading.':'No chart data is available. Use Refresh chart data to try again.'}</p></section><section id="chart-explanation" className="card jumpTarget" tabIndex="-1"><h2>Chart explanation unavailable</h2><p>Explanation requires a valid chart response.</p></section></>}
 {data&&<><section id="chart-display" className={'card jumpTarget alertChartPanel '+(expanded?'alertChartExpanded':'')} tabIndex="-1"><div className="alertChartHeading"><div><span className="eyebrow">{data.historical?'SESSION REVIEW / NOT LIVE':'CLOSED-CANDLE OBSERVATION'}</span><h2>{data.symbol} / {data.minutes}m</h2><p>Closed through {formatTimestamp(data.as_of)} / last close {formatPrice(data.bars.at(-1)?.close)}</p></div><button aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)}>{expanded?'Close full screen':'Full screen'}</button></div><div className="alertChartToolbar"><button aria-pressed={zoom==='near'} onClick={()=>setZoom('near')}>Recent 24 candles</button><button aria-pressed={zoom==='session'} onClick={()=>setZoom('session')}>Full chart range</button></div><InteractiveChart data={data} layout={layout} zoom={zoom} expanded={expanded} textSize={textSize}/></section><LevelList data={data}/><ChartExplanation data={data}/><p className="muted">Option OI / volume: {data.options?.length?`reported snapshot for ${data.expiry}; ${data.option_timing}`:'Time-matched data unavailable. Missing is not zero.'} Index spot volume is unavailable.</p></>}
 </div>;
}
