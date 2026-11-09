import OIDistribution from './OIDistribution.jsx';
import React,{useState} from 'react';
import {formatNumber as fmt,selectOptionRows} from './presentation.mjs';
import {OptionPositioning} from './Research';
import OptionLiquidity from './OptionLiquidity.jsx';
import OptionExplorer from './OptionExplorer.jsx';
import NiftyPlan from './NiftyPlan.jsx';
import StrikeGuide from './StrikeGuide';
import OptionsGreeksGex from './OptionsGreeksGex.jsx';
import ExpiryPinNote from './ExpiryPinNote.jsx';
function Options({options,research,guided,usable=false}){
 const [all,setAll]=useState(false),[greeks,setGreeks]=useState(false);
 const {rows,atm}=selectOptionRows(options,all);
 return <><div id="options-positioning" className="jumpTarget" tabIndex="-1"><div className="pageIntro"><span className="eyebrow">OPTIONS / {options.expiry}</span><h2>Options overview</h2><p><strong>{options.symbol} · Expiry {options.expiry}</strong> — compare calls and puts around the current price. OI is positioning context, not proof of the next move.</p></div>
 {['NIFTY','BANKNIFTY','SENSEX'].includes(options.symbol)&&<NiftyPlan key={options.symbol} symbol={options.symbol} research={research} usable={usable}/>}
 {guided&&<div className="explainStrip"><b>Start here</b><span>CE = calls. PE = puts. OI = outstanding contracts. The highlighted strike is nearest to the index. Changes are versus the previous day. ATM means the strike nearest to the index. IV means implied volatility: the movement priced into options, not a guaranteed forecast.</span></div>}
 <div className="explainStrip"><span>Largest call OI at <b>{fmt(options.max_call_oi_strike,0)}</b></span><span>Largest put OI at <b>{fmt(options.max_put_oi_strike,0)}</b></span><span>Concentrations can shift; these levels are not guaranteed resistance or support.</span></div><OptionPositioning research={research}/>
 </div><div id="options-risk" className="jumpTarget" tabIndex="-1"><ExpiryPinNote options={options}/><OIDistribution key={`distribution-${options.symbol}-${options.expiry}`} options={options} usable={usable}/>
  <StrikeGuide key={`strikes-${options.symbol}-${options.expiry}`} options={options} usable={usable}/>
 <OptionsGreeksGex key={`greeks-${options.symbol}-${options.expiry}`} symbol={options.symbol} expiry={options.expiry}/>
 <OptionLiquidity options={options} usable={usable}/>
 <OptionExplorer key={options.symbol} options={options} usable={usable}/>
 </div><section id="options-chain" className="card jumpTarget" tabIndex="-1"><div className="tableHeader"><div><h3>Option chain</h3><span className="muted">{rows.length} of {options.rows.length} strikes / nearest ATM {fmt(atm,0)}</span></div><div className="controls"><label><input type="checkbox" checked={all} onChange={e=>setAll(e.target.checked)}/> All strikes</label><label><input type="checkbox" checked={greeks} onChange={e=>setGreeks(e.target.checked)}/> Greeks</label></div></div>
 <div className="desktopOnly tableWrap chainTable"><table><caption>OI change versus previous day. IV is percent. A dash means unavailable.</caption><thead><tr><th>Call OI change</th><th>Call OI</th><th>Call IV</th><th>Call price</th>{greeks&&<th>Call Delta / Gamma / Theta / Vega</th>}<th>Strike</th><th>Put price</th><th>Put IV</th><th>Put OI</th><th>Put OI change</th>{greeks&&<th>Put Delta / Gamma / Theta / Vega</th>}</tr></thead><tbody>{rows.map(r=><tr key={r.strike} className={r.strike===atm?'atmRow':''}><td>{fmt(r.ce_oi_change,0)}</td><td>{fmt(r.ce_oi,0)}</td><td>{fmt(r.ce_iv)}</td><td>{fmt(r.ce_ltp)}</td>{greeks&&<td>{['delta','gamma','theta','vega'].map(k=>fmt(r.ce_greeks?.[k],4)).join(' / ')}</td>}<th scope="row">{fmt(r.strike,0)}{r.strike===atm&&<small className="block">ATM</small>}</th><td>{fmt(r.pe_ltp)}</td><td>{fmt(r.pe_iv)}</td><td>{fmt(r.pe_oi,0)}</td><td>{fmt(r.pe_oi_change,0)}</td>{greeks&&<td>{['delta','gamma','theta','vega'].map(k=>fmt(r.pe_greeks?.[k],4)).join(' / ')}</td>}</tr>)}</tbody></table></div>
 <div className="mobileOnly strikeList">{rows.map(r=><article className={'strikeCard '+(r.strike===atm?'atmRow':'')} key={r.strike}><div className="tableHeader"><strong>Strike {fmt(r.strike,0)}</strong>{r.strike===atm&&<span className="pill">Nearest ATM</span>}</div><div className="optionLegs">{['ce','pe'].map(side=><div key={side}><h4>{side==='ce'?'Call (CE)':'Put (PE)'}</h4><dl className="metrics">{[['Price','ltp'],['OI','oi'],['OI change','oi_change'],['IV %','iv']].map(([label,key])=><React.Fragment key={key}><dt>{label}</dt><dd>{fmt(r[side+'_'+key],key.includes('oi')?0:2)}</dd></React.Fragment>)}{greeks&&['delta','gamma','theta','vega'].map(k=><React.Fragment key={k}><dt>{k}</dt><dd>{fmt(r[side+'_greeks']?.[k],4)}</dd></React.Fragment>)}</dl></div>)}</div></article>)}</div></section></>;
}

export default React.memo(Options);
