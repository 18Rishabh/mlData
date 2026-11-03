import {ConceptGuide} from './TechnicalDetails';
import React from 'react';
import AlertGuide from './AlertGuide';
export const glossary=[
 ['Candle','A summary of price over a period: open, highest, lowest and close. A 5-minute candle is complete only after those five minutes end.'],
 ['EMA 20 / 50','Moving averages that give recent prices more weight. A 20-period average reacts faster than a 50-period average. Alignment describes trend, not certainty.'],
 ['RSI','Momentum on a 0-100 scale. High or low RSI can persist during a strong trend; it is not an automatic reversal signal.'],
 ['ADX / DI','ADX measures trend strength, not its direction. The +DI and -DI components help describe directional pressure.'],
 ['ATR','Average true range estimates recent price movement in points. It helps put a large candle or breakout into volatility context.'],
 ['Breakout / failed breakout','A breakout moves beyond a reference level. Our follow-through rule needs two closed 5-minute candles beyond a buffer. A return inside can mark failure.'],
 ['Support / resistance','Areas where price has previously reacted. Here they are reference levels to watch, not barriers that must hold.'],
 ['Demand / supply candidate','A zone derived from a confirmed price pivot. It does not reveal actual resting orders or prove institutional buying or selling.'],
 ['CE / PE','CE means call option; PE means put option. Option premiums also depend on volatility, time and other factors, not just index direction.'],
 ['Strike / ATM','Strike is an option contract price level. ATM means at the money: the available strike nearest to the index price.'],
 ['OI / OI change','Open interest counts outstanding contracts. Change is relative to the stated baseline. OI alone cannot identify who bought or wrote options.'],
 ['PCR','Put open interest divided by call open interest in this chain. A high or low ratio is context, not a standalone buy or sell signal.'],
 ['IV / Greeks','Implied volatility reflects volatility embedded in option prices. Greeks describe sensitivities to price, time and volatility. High IV does not establish direction.'],
 ['Seven-session history','The latest seven returned daily bars before today. Rolling ATM samples can change strike or expiry, so they are not one fixed-contract investment.']
];
function Learn(){
 return <><div className="pageIntro"><span className="eyebrow">LEARN THE DESK</span><h2>Understand the evidence first.</h2><p>Start with price, then context, then the condition that would prove your idea wrong.</p></div>
 <AlertGuide/>
 <div className="guideSteps">{[['01','Check freshness','If the data is old, treat everything as a historical snapshot.'],['02','Compare timeframes','Use 5 minutes for the immediate move and 15 minutes for broader context.'],['03','Wait for confirmation','A candle crossing a level is different from two closes holding beyond it.'],['04','Read the invalidation','Know what price behavior would weaken the scenario. Alerts are prompts to review.']].map(([n,title,text])=><article className="card" key={n}><span className="stepNumber">{n}</span><h3>{title}</h3><p>{text}</p></article>)}</div>
 <section className="card"><h3>Trading terms, in plain language</h3><div className="glossary">{glossary.map(([term,meaning])=><details key={term}><summary>{term}</summary><p>{meaning}</p></details>)}</div></section><section className="card"><h3>Technical indicators and market structure</h3><p>Open a concept for its meaning and limitations. Experimental concepts do not generate alerts.</p><ConceptGuide/></section></>;
}

export default React.memo(Learn);
