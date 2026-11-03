import React,{useEffect,useState} from 'react';
import TradeBudget from './TradeBudget.jsx';
import {formatPrice as price,formatNumber as number,formatTimestamp} from './presentation.mjs';
import {compareContracts,expiryScenario,greekScenario,numericInput,lotScenario} from './optionRisk.mjs';

export function ScenarioResults({expiry,greek}){
 return <div className="riskResults" aria-live="polite">
  <article><h4>At expiry / per unit</h4>{expiry.ok?<dl className="metrics"><dt>Intrinsic value</dt><dd>₹{price(expiry.intrinsic)}</dd><dt>Hypothetical P&amp;L</dt><dd className={expiry.pnl>=0?'up':'down'}>₹{price(expiry.pnl)}</dd><dt>Expiry break-even index</dt><dd>{expiry.breakeven==null?'Not reachable':price(expiry.breakeven)}</dd><dt>Maximum loss, including assumed costs</dt><dd>₹{price(expiry.maxLoss)}</dd></dl>:<p className="warning">{expiry.reason}</p>}</article>
  <article><h4>Before expiry / rough estimate</h4>{greek.ok?<><dl className="metrics"><dt>Estimated exit bid</dt><dd>₹{price(greek.exit)}</dd><dt>Hypothetical P&amp;L per unit</dt><dd className={greek.pnl>=0?'up':'down'}>₹{price(greek.pnl)}</dd></dl><details><summary>What contributes to the estimate?</summary><dl className="metrics">{Object.entries(greek.effects).map(([key,value])=><React.Fragment key={key}><dt>{key}</dt><dd>₹{price(value)}</dd></React.Fragment>)}</dl></details></>:<p className="warning">{greek.reason}</p>}</article>
 </div>;
}

export function LotResults({result}){
 return <section className="lotResults"><h4>Hypothetical lot totals</h4>{result.ok?<><p>{result.lots} lot(s) × {result.size} units = {result.quantity} units. Matched to this contract.</p><dl className="metrics">{[['Ask premium',result.premium],['Entered cost allowance',result.cost],['Maximum loss including costs',result.maxLoss],['Expiry scenario P&L',result.expiryPnl],['Before-expiry estimated P&L',result.greekPnl]].map(([label,value])=><React.Fragment key={label}><dt>{label}</dt><dd>{value==null?'Unavailable':'₹'+price(value)}</dd></React.Fragment>)}</dl></>:<p className="warning">{result.reason}</p>}</section>;
}

export default function OptionRisk({options,usable=false,metadataAt=null}){
 const [side,setSide]=useState('ce'),[sort,setSort]=useState('distance'),[selection,setSelection]=useState(null);
 const [move,setMove]=useState('0'),[hours,setHours]=useState('0'),[iv,setIv]=useState('0'),[cost,setCost]=useState('0'),[expiryMove,setExpiryMove]=useState('0');
 const [lots,setLots]=useState('1');
 const [now,setNow]=useState(Date.now());
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);
 const rows=compareContracts(options,side,sort);
 // A chosen contract never silently switches when ATM moves or the contract disappears.
 const nearest=compareContracts(options,side).reduce((best,r)=>!best||Math.abs(r.strike-options.spot)<Math.abs(best.strike-options.spot)?r:best,null);
 useEffect(()=>{if(!selection&&nearest)setSelection({strike:nearest.strike,id:nearest[side+'_security_id']});},[selection,nearest,side]);
 const selected=selection|| (nearest?{strike:nearest.strike,id:nearest[side+'_security_id']}:null);
 const row=options?.rows?.find(r=>r.strike===selected?.strike&&r[side+'_security_id']===selected?.id);
 const common={options,row,side,usable,now,cost:numericInput(cost)};
 const expirationMove=numericInput(expiryMove);
 const expiry=expiryScenario({...common,expirySpot:Number.isFinite(expirationMove)&&expirationMove>=-100&&expirationMove<=100?options.spot*(1+expirationMove/100):NaN});
 const greek=greekScenario({...common,movePct:numericInput(move),hours:numericInput(hours),ivPoints:numericInput(iv)});
 const total=lotScenario({...common,metadataAt,lots:numericInput(lots)},expiry,greek);
 const reset=()=>{setMove('0');setHours('0');setIv('0');setCost('0');setExpiryMove('0');setLots('1');};
 const choose=r=>{setSelection({strike:r.strike,id:r[side+'_security_id']});reset();};
 return <section className="card optionRisk" aria-label="Option comparison and risk scenarios">
  <div className="tableHeader"><div><span className="eyebrow">COMPARE &amp; EXPLORE</span><h3>Contract comparison &amp; risk</h3></div><div className="controls"><label>Option type <select value={side} onChange={e=>{setSide(e.target.value);setSelection(null);reset();}}><option value="ce">Bought call</option><option value="pe">Bought put</option></select></label><label>Sort nearby strikes <select value={sort} onChange={e=>setSort(e.target.value)}><option value="distance">Strike</option><option value="spread">Spread % (lowest first)</option></select></label></div></div>
  <p className={usable?'muted':'warning'}>{usable?'Compare five strikes nearest to the index in this expiry. No automatic recommendation or order.':'Historical comparison only. Current scenarios paused until inputs are fresh and complete.'}</p>
  <p className="muted">{options?.symbol} / expiry {options?.expiry||'unavailable'} / received {formatTimestamp(options?.received_at)}. Receipt time does not independently verify exchange quote age.</p>
  <div className="contractCompareGrid">{rows.map(r=><article key={r.strike} className={r.strike===row?.strike?'comparisonSelected':''}><div className="tableHeader"><b>{price(r.strike)} {side==='ce'?'Call':'Put'}</b><button aria-pressed={r.strike===row?.strike} onClick={()=>choose(r)}>Explore</button></div><dl className="metrics">{[['Bid / ask',price(r[side+'_bid'])+' / '+price(r[side+'_ask'])],['Spread %',price(r.liquidity.percent)],['Bid / ask units',number(r[side+'_bid_quantity'],0)+' / '+number(r[side+'_ask_quantity'],0)],['Volume',number(r[side+'_volume'],0)],['OI',number(r[side+'_oi'],0)],['Delta',number(r[side+'_greeks']?.delta,3)]].map(([label,value])=><React.Fragment key={label}><dt>{label}</dt><dd>{value}</dd></React.Fragment>)}</dl><small>{r.liquidity.status}</small></article>)}</div>
  {!rows.length&&<p>No comparable contracts available.</p>}
  <details className="riskSimulator"><summary>Explore hypothetical risk / {price(row?.strike)} {side==='ce'?'Call':'Put'}</summary>
   <p><b>Bought option only. Base calculations are rupees per option unit, not per lot.</b> Separate lot totals require a current instrument-file match; these are hypothetical amounts, not an order or suggested position size.</p>
   <p>Contract ID {row?.[side+'_security_id']||'unavailable'} / entry assumption: latest ask ₹{price(row?.[side+'_ask'])}. Inputs recalculate against each new snapshot; this is not a saved trade.</p>
   <div className="riskInputs"><label>Assumed total costs per unit (₹)<input type="number" min="0" step="0.01" value={cost} onChange={e=>setCost(e.target.value)}/></label><label>Index move by expiry (%)<input type="number" min="-100" max="100" step="0.5" value={expiryMove} onChange={e=>setExpiryMove(e.target.value)}/></label></div>
   <p className="muted">Scenario expiry index: {Number.isFinite(expirationMove)&&expirationMove>=-100&&expirationMove<=100?price(options.spot*(1+expirationMove/100)):'Unverified'}. Costs default to zero: brokerage, taxes and other charges are excluded unless you enter an allowance. Expiry payoff uses intrinsic value less ask premium and this allowance.</p>
   <h4>Before-expiry assumptions</h4><div className="riskInputs"><label>Index move (%)<input type="number" min="-1" max="1" step="0.1" value={move} onChange={e=>setMove(e.target.value)}/></label><label>Elapsed calendar hours<input type="number" min="0" max="24" step="1" value={hours} onChange={e=>setHours(e.target.value)}/></label><label>IV change (percentage points)<input type="number" min="-2" max="2" step="0.25" value={iv} onChange={e=>setIv(e.target.value)}/></label></div>
   <ScenarioResults expiry={expiry} greek={greek}/>
   <div className="riskInputs"><label>Hypothetical number of lots<input type="number" min="1" max="100" step="1" value={lots} onChange={e=>setLots(e.target.value)}/></label></div>
   <p className="muted">Instrument metadata retrieved {formatTimestamp(metadataAt)}. Matched by exchange, underlying, contract ID, expiry, strike and side. Cost allowance above is per unit and is multiplied by units here.</p>
   <LotResults result={total}/>
   {['NIFTY','SENSEX'].includes(options?.symbol)&&<TradeBudget key={`${options.symbol}-${options.expiry}-${side}-${selected?.id}-${new Date(now+19800000).toISOString().slice(0,10)}`} input={{...common,metadataAt}}/>}
   <p className="warning">Greek estimates assume unchanged sensitivities and bid/ask spread, daily theta and vega per one IV percentage point. They are limited to small changes and withheld within 24 hours of expiry. Actual prices and execution can differ substantially. A spot-index invalidation level is not an option-premium stop.</p>
   <details><summary>Calculation and data references</summary><p>Estimated midpoint change = delta × index move + ½ × gamma × move² + theta × elapsed days + vega × IV-point change. Estimated exit bid subtracts half the current spread. P&amp;L subtracts the current ask and assumed costs. An unchanged scenario therefore includes the full quoted spread.</p><p><a href="https://dhanhq.co/docs/v2/option-chain/" target="_blank" rel="noreferrer">Dhan chain fields</a> / <a href="https://www.optionseducation.org/advancedconcepts/volatility-the-greeks" target="_blank" rel="noreferrer">Understanding option Greeks</a></p></details>
  </details>
 </section>;
}
