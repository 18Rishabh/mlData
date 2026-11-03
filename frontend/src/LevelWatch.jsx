import React,{useEffect,useRef,useState} from 'react';
import {createChart,CandlestickSeries,LineSeries} from 'lightweight-charts';
import {formatPrice as fmt,formatTimestamp as stamp} from './presentation.mjs';
import BuyingWatch from './BuyingWatch';

const colors={DEMA10:'#62dfff',DEMA20:'#ffd36b',DEMA50:'#c6a2ff',EMA50:'#a8ce93',EMA200:'#ff9bc6'};
export function LevelReferences({watch={}}){
 return <div className="levelWatchReferences">{[['Support','support'],['Resistance','resistance']].map(([label,key])=><div key={key}><b>{label} / nearest references</b>{watch[key]?.length?watch[key].map(r=><p key={r.name}><strong>{fmt(r.price)}</strong><span>{r.name}</span></p>):<p>Unavailable</p>}</div>)}</div>;
}
export default function LevelWatch({research={},symbol,usable=false}){
 const [frame,setFrame]=useState('5'),[longer,setLonger]=useState(false),[selected,setSelected]=useState(null);
 const host=useRef(null),api=useRef(null),dataRef=useRef(null),viewKey=useRef('');
 const watch=research.level_watch?.[frame]||{},bars=research.chart_bars?.[frame]||[];
 dataRef.current={bars,watch};
 useEffect(()=>{
  const chart=createChart(host.current,{autoSize:true,layout:{background:{color:'#0e1b26'},textColor:'#b8c9d7',attributionLogo:true},
   grid:{vertLines:{color:'#183042'},horzLines:{color:'#183042'}},
   handleScale:{mouseWheel:false,pinch:true},handleScroll:{vertTouchDrag:false,horzTouchDrag:true,mouseWheel:false},
   timeScale:{timeVisible:true,tickMarkFormatter:t=>new Date(t*1000).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hour12:false})},
   localization:{timeFormatter:t=>stamp(t*1000)}});
  const candles=chart.addSeries(CandlestickSeries,{upColor:'#4fdaa0',downColor:'#ff7272',wickUpColor:'#4fdaa0',wickDownColor:'#ff7272',borderVisible:false});
  const lines=Object.fromEntries(Object.entries(colors).map(([name,color])=>[name,chart.addSeries(LineSeries,{color,lineWidth:2,priceLineVisible:false,lastValueVisible:false})]));
  api.current={chart,candles,lines,refs:new Map()};
  chart.subscribeCrosshairMove(p=>{
   if(!p.time){setSelected(null);return;}
   const {bars,watch}=dataRef.current;
   const bar=bars.find(b=>Date.parse(b.time)/1000===p.time);
   setSelected(bar?{time:bar.time,close:bar.close,values:Object.fromEntries(Object.keys(colors).map(k=>[k,watch.lines?.[k]?.find(v=>v.time===p.time)?.value]))}:null);
  });
  return()=>{chart.remove();api.current=null;viewKey.current='';};
 },[]);
 useEffect(()=>{
  const a=api.current;if(!a)return;
  a.candles.setData(bars.map(b=>({...b,time:Date.parse(b.time)/1000})));
  for(const name of Object.keys(colors)){
   a.lines[name].setData(watch.lines?.[name]||[]);
   a.lines[name].applyOptions({visible:name.startsWith('DEMA')||longer});
  }
  const keep=new Set();
  for(const [key,color] of [['support','#4fdaa0'],['resistance','#ff7272']]){
   for(const r of watch[key]||[]){
    // Current reference segments begin only after their availability; no look-ahead.
    const eligible=bars.filter(b=>Date.parse(b.time)>=Date.parse(r.available_at));
    if(!eligible.length)continue;
    const id=key+'|'+r.name;keep.add(id);
    let line=a.refs.get(id);
    if(!line){line=a.chart.addSeries(LineSeries,{color,lineWidth:1,lineStyle:2,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});a.refs.set(id,line);}
    line.setData(eligible.map(b=>({time:Date.parse(b.time)/1000,value:r.price})));
   }
  }
  for(const [id,line] of a.refs){if(!keep.has(id)){a.chart.removeSeries(line);a.refs.delete(id);}}
  const key=symbol+'|'+frame;
  if(viewKey.current!==key){setSelected(null);if(bars.length){a.chart.timeScale().setVisibleLogicalRange({from:Math.max(0,bars.length-50),to:bars.length+2});viewKey.current=key;}}
 },[research,frame,symbol,longer]);
 const current=selected||{time:watch.as_of,close:watch.close,values:watch.values||{}};
 return <section className="card researchCard levelWatchCard">
  <div className="tableHeader"><div><span className="eyebrow">CLOSED PRICE / LEVELS</span><h3>DEMA &amp; support / resistance / {symbol}</h3></div><div className="chartControls" aria-label="Level watch timeframe">{['5','15'].map(v=><button key={v} aria-pressed={frame===v} onClick={()=>setFrame(v)}>{v} min</button>)}<button onClick={()=>api.current?.chart.timeScale().setVisibleLogicalRange({from:Math.max(0,bars.length-50),to:bars.length+2})}>Latest candles</button></div></div>
  <p className="muted">DEMA10 / DEMA20 / DEMA50 use 10 / 20 / 50 candles of the selected timeframe. Faster lines can whipsaw in sideways markets.</p>
  {(!usable||watch.status!=='READY')&&<p className="warning">Live interpretation paused. {watch.reason||'Fresh, complete inputs required.'}</p>}
  <label className="checkLabel"><input type="checkbox" checked={longer} onChange={e=>setLonger(e.target.checked)}/> Show EMA50 / EMA200 trend lines</label>
  <p className="muted">{selected?'Selected candle opened':'Latest candle closed'} {stamp(current.time)} / Close <b>{fmt(current.close)}</b></p>
  <div className="levelWatchValues">{Object.entries(colors).map(([name,color])=><span key={name}><i style={{background:color}}/>{name} <b>{fmt(current.values[name])}</b></span>)}</div>
  <div className="chartHost levelWatchChart" ref={host} aria-label={`${symbol} ${frame} minute DEMA and reference chart`}/>
  {!bars.length&&<p>No completed candles available.</p>}
  <LevelReferences watch={watch}/>
  <BuyingWatch buying={research.buying_watch} usable={usable}/>
  <h4>Latest {frame}m candle / what changed</h4>
  {usable&&watch.status==='READY'?(watch.events?.length?<ul className="levelWatchEvents">{watch.events.map(e=><li key={e.name}><b>{e.name} / {e.state}</b><span>{fmt(e.price)} · {stamp(e.observed_at)}</span><small>{e.explanation}</small></li>)}</ul>:<p>No qualifying cross, failed break or rejected test on this close.</p>):<p>Current event interpretation is unavailable.</p>}
  <details><summary>How to read this chart</summary><p>Support references are below the latest closed price; resistance references are above. Names preserve their original source. A crossed level may change sides without proving it will hold. Dashed lines show current references only after they became available.</p><p>Crosses need a close beyond a 0.15 × prior ATR14 buffer. Failed breaks return through the line on the next candle. Wick tests use the line known before the candle. One close is not follow-through or an entry signal. DEMA50 needs 99 complete candles; EMA200 needs 200; missing values stay unavailable.</p><p>Telegram combines 5m / 15m events closing together and shares a 15-minute per-index cooldown with new setup alerts. The alert archive retains observations. Swipe to explore; pinch to zoom. Times use IST. Charts by <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">TradingView Lightweight Charts</a>.</p></details>
 </section>;
}
