import React, {useState} from 'react';
import {formatTimestamp} from './presentation.mjs';
export function CrossoverReview({review}){
 if(!review)return null;
 return <section className="crossoverReview" aria-label="Crossover assessment">
 <h4>{review.pair}: {review.verdict}</h4>
 <p><b>What supports it</b></p>{review.support?.length?<ul>{review.support.map(x=><li key={x}>{x}</li>)}</ul>:<p>No supporting evidence established.</p>}
 <p><b>Risks and missing confirmation</b></p>{[...(review.concerns||[]),...(review.missing||[])].length?<ul>{[...(review.concerns||[]),...(review.missing||[])].map(x=><li key={x}>{x}</li>)}</ul>:<p>No conflict in these selected checks; false signals are still possible.</p>}
 <p>{review.volume_context}</p>
 <p><b>What to wait for:</b> {review.next_check}</p>
 <p><b>Invalidation references:</b> {review.invalidation}</p>
 <small>{review.note} Strong close: directional body at least half the candle range, close in the outer quarter and beyond both averages. EMA periods count candles of this timeframe, not days.</small>
 </section>;
}
export default function IndicatorSignals({research,usable,frame='5',option=false}){
 const [chosen,setChosen]=useState(frame);
 frame=chosen;
 const signal=research.indicator_signals?.[frame];
 const ready=usable&&signal?.status==='READY';
 return <section className="card indicatorSignals"><h3>Indicator signals · {frame} min</h3>
 <div className="controls">{['5','15'].map(v=><button key={v} aria-pressed={frame===v} onClick={()=>setChosen(v)}>{v} min</button>)}</div><p>15-minute closes are the primary pattern-alert timeframe; 5 minutes gives earlier chart context. Candle alerts require a later range break. This is not a tested accuracy ranking or a recommended holding period.</p>
 <p><b>{ready?signal.summary:'Historical / live interpretation paused'}</b></p>
 <small>Completed {formatTimestamp(signal?.as_of)}. Signals describe this instrument, not a Buy/Sell instruction.</small>
 <p>{signal?.context||'Waiting for enough completed candles.'}</p>
 {ready&&<CrossoverReview review={signal.crossover_review}/>}
 {ready?(signal.events?.length?<div className="signalCards">{signal.events.map(e=><article key={e.key} className={['PATTERN WATCH','CANDLE WATCH'].includes(e.category)?(e.category==='CANDLE WATCH'?'candleWatch':'patternWatch'):''}>{['PATTERN WATCH','CANDLE WATCH'].includes(e.category)&&<span className="patternBadge">{e.category} / {e.stage?.replaceAll('_',' ')}</span>}<b>{['PATTERN WATCH','CANDLE WATCH'].includes(e.category)?'':e.direction==='UP'?'Bullish':e.direction==='DOWN'?'Bearish':'Neutral'} {e.title}</b><p>{e.message}</p>{['PATTERN WATCH','CANDLE WATCH'].includes(e.category)&&<><p><b>Watch next:</b> {e.next_check}</p>{e.invalidation&&<p><b>Invalidation:</b> {e.invalidation}</p>}<p>{e.cautions?.join(' ')}</p></>}{e.assessment&&e.key!=='EMA20_30'&&<details><summary>Supporting checks and risks</summary><CrossoverReview review={e.assessment}/></details>}</article>)}</div>:<p>No new indicator crossing or pattern on this candle.</p>):<p>Fresh, complete inputs are required before showing current signals.</p>}
 <small>{signal?.caution} {option?'This exact contract is not monitored by Telegram.':'Telegram monitors regular index events and new 15-minute pattern observations; startup/recovery establishes a baseline. Same-family repeats have a 10-minute cooldown.'}</small>
 </section>;
}
