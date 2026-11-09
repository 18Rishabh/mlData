import React from 'react';
import CandleInspector from './CandleInspector';
import {formatNumber,formatTimestamp} from './presentation.mjs';
const number=value=>Number.isFinite(value)?formatNumber(value,2):'Unavailable';
export default function ChartCandleDetails({bar,frame,selected,overlays,usable,onLatest}){
 const finite=(...keys)=>keys.every(k=>Number.isFinite(bar?.[k]));
 const trend=finite('close','ema20','ema50')?(bar.close>bar.ema20&&bar.close>bar.ema50?'Close above EMA20 and EMA50.':bar.close<bar.ema20&&bar.close<bar.ema50?'Close below EMA20 and EMA50.':'Close between or on the averages; trend evidence is mixed.'):'Average comparison unavailable.';
 return <section className="chartCandleDetails" aria-label="Selected candle analysis">
 <div className="tableHeader"><h4>Candle inspector · {frame} min</h4><button type="button" onClick={onLatest}>Return to latest</button></div>
 <p className="muted">{selected?'Historical candle selection.':usable?'Latest completed candle snapshot.':'Historical snapshot / live interpretation paused.'} {bar?`Closed ${formatTimestamp((bar.time+Number(frame)*60)*1000)}.`:'No completed candle available.'} All readings below belong to this candle.</p>
 <CandleInspector bar={bar} selected={selected} frame={frame} ema={overlays.ema} ema30={overlays.ema30}/>
 <div className="chartReadingGrid">
 <article><h4>Trend · EMA20 / EMA50</h4><p>{trend}</p><small>Averages can lag; a cross can reverse.</small></article>
 <article><h4>Momentum · RSI</h4><b>{number(bar?.rsi)}</b><p>{finite('rsi')?(bar.rsi>50?'Above 50: upward momentum bias.':bar.rsi<50?'Below 50: downward momentum bias.':'At 50: neutral reference.'):'RSI unavailable for this candle.'}</p><small>30 / 70 are reference areas, not automatic reversals.</small></article>
 <article><h4>Momentum · MACD</h4><p>MACD <b>{number(bar?.macd)}</b> · Signal <b>{number(bar?.macd_signal)}</b></p><p>{finite('macd','macd_signal')?(bar.macd>bar.macd_signal?'MACD above signal.':bar.macd<bar.macd_signal?'MACD below signal.':'MACD on signal.'):'MACD comparison unavailable.'}</p><small>A crossing describes a shift; it is not entry confirmation.</small></article>
 <article><h4>Strength · ADX / DI</h4><p>ADX <b>{number(bar?.adx)}</b> · +DI <b>{number(bar?.plus_di)}</b> · −DI <b>{number(bar?.minus_di)}</b></p><p>{finite('adx')?(bar.adx>=25?'ADX at or above the 25 strength reference.':'ADX below the 25 strength reference.'):'Strength unavailable.'} {finite('plus_di','minus_di')?(bar.plus_di>bar.minus_di?'+DI higher: upward directional pressure.':bar.plus_di<bar.minus_di?'−DI higher: downward directional pressure.':'DI readings equal.'):'Directional pressure unavailable.'}</p><small>ADX measures strength, not direction. Conflicting readings can coexist.</small></article>
 </div><small>These are descriptions of completed candles, not Buy/Sell instructions. Event evidence and next checks appear below.</small>
 </section>;
}
