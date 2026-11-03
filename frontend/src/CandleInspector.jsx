import React from 'react';
import {formatPrice,formatTimestamp} from './presentation.mjs';
export default function CandleInspector({bar,selected=false,frame,ema=true,ema30=false}){
 return <section className="candleInspector" aria-label="Candle values">
 <div className="candleHeading"><strong>{bar?.developing?'Developing snapshot':selected?'Selected candle':'Latest completed candle'} · {frame} min</strong><time>{bar?formatTimestamp(bar.time*1000):'No completed candle available'}</time></div>
 <div className="candleMetrics">{[['Open',bar?.open],['High',bar?.high],['Low',bar?.low],[bar?.developing?'Latest 1m close':'Close',bar?.close]].map(([label,value])=><div key={label}><span>{label}</span><b>{formatPrice(value)}</b></div>)}</div>
 {ema&&!bar?.developing&&<div className="candleEma"><span><i className="ema20Key"/>EMA 20 <b>{formatPrice(bar?.ema20)}</b></span><span><i className="ema50Key"/>EMA 50 <b>{formatPrice(bar?.ema50)}</b></span></div>}
 {ema30&&!bar?.developing&&<div className="candle30">EMA 30 (green) <b>{formatPrice(bar?.ema30)}</b></div>}
 <small>Time is candle start (IST). Hover or touch and hold to inspect a completed candle.</small>
 </section>;
}
