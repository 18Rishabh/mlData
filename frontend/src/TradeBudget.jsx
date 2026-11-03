import React,{useState} from 'react';
import {numericInput} from './optionRisk.mjs';
import {tradeBudget} from './tradeBudget.mjs';
import {formatPrice as price} from './presentation.mjs';

export default function TradeBudget({input}){
 const [mode,setMode]=useState('intraday');
 const [values,setValues]=useState({lossUsed:'',reservedRisk:'',availableCapital:'',cost:'',stop:'',holdDate:''});
 const [confirmed,setConfirmed]=useState(false);
 const set=(name,value)=>{setValues(old=>({...old,[name]:value}));setConfirmed(false);};
 const result=tradeBudget({...input,mode,...Object.fromEntries(['lossUsed','reservedRisk','availableCapital','cost','stop'].map(k=>[k,numericInput(values[k])])),holdUntil:values.holdDate?values.holdDate+'T15:00:00+05:30':null});
 return <section className="lotResults" aria-label={`${input.options?.symbol||'Index'} personal risk budget`}>
  <h4>Your {input.options?.symbol||'index'} risk budget</h4>
  <p>Capital ₹1,00,000 · Per trade ₹3,000 · Per day ₹5,000</p>
  <p>Budget check for the selected contract only. It does not choose CE or PE or establish an entry signal.</p>
  <label>Plan <select value={mode} onChange={e=>{setMode(e.target.value);setConfirmed(false);}}><option value="intraday">Intraday</option><option value="overnight">Overnight holding</option></select></label>
  <div className="riskInputs">{[['lossUsed','Losses already taken today, including charges (₹)'],['reservedRisk','Risk reserved for all open positions (₹)'],['availableCapital','Currently available capital (₹)'],['cost','Round-trip costs and slippage allowance per unit (₹)'],...(mode==='intraday'?[['stop','Planned option exit premium (₹ per unit)']]:[])].map(([name,label])=><label key={name}>{label}<input type="number" min="0" step="0.01" value={values[name]} onChange={e=>set(name,e.target.value)}/></label>)}
  {mode==='overnight'&&<label>Planned exit date (15:00 IST)<input type="date" value={values.holdDate} onChange={e=>set('holdDate',e.target.value)}/></label>}</div>
  <p className="muted">One shared daily budget across NIFTY and SENSEX. Manual inputs, not linked to your account or synchronized between index panels. Enter combined losses and open-position risk across both indices, and 0 explicitly where appropriate. Count losing trades without offsetting them with profits. Refresh these values after each trade.</p>
  <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I checked these figures against my current positions.</label>
  <div aria-live="polite">{!confirmed?<p className="warning">WAIT — verify today's risk inputs.</p>:!result.ok?<p className="warning">{result.reason}</p>:<><b>Hypothetical budget ceiling: {result.lots} lot(s), {result.quantity} units</b><dl className="metrics">{[['Remaining daily risk',result.remaining],['Risk available for this trade',result.budget],['Planned loss including allowance',result.plannedLoss],['Premium payable',result.premium],['Full premium at risk plus allowance',result.fullPremiumRisk]].map(([label,value])=><React.Fragment key={label}><dt>{label}</dt><dd>₹{price(value)}</dd></React.Fragment>)}</dl></>}</div>
  <p className="warning">{mode==='overnight'?'Overnight sizing uses the full premium plus your allowance because a stop cannot protect against every gap. Daily/hourly direction and event checks are still required.':'Intraday sizing assumes an exit at your entered premium. Slippage or gaps can exceed the planned loss; the full premium remains at risk. Close an intraday plan within the session.'} Quotes are indicative. This is not an order, reserved budget or guaranteed loss cap.</p>
 </section>;
}
