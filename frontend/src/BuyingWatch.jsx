import React from 'react';
import {formatPrice as fmt,formatTimestamp as stamp} from './presentation.mjs';
import GreekReview from './GreekReview';
import {historyLines} from './watchHistory.mjs';
import {planLines} from './watchPlan.mjs';

export function OptionActivity({buying={}}){
 const option=buying.options||{},obs=option.observations||{};
 return <details><summary>Option OI &amp; volume / expiry {option.expiry||'unavailable'}</summary>
  <p>Highest OI strikes in the returned chain; these are positioning references, not guaranteed support/resistance.</p>
  {['CE','PE'].map(side=><p key={side}><b>{side} OI:</b> {(buying.oi_leaders?.[side]||[]).map(r=>`${fmt(r.strike)}: ${fmt(r.oi)}`).join(' / ')||'Unavailable'}</p>)}
  {obs.status==='READY'?<><p>Observed {stamp(obs.from)} to {stamp(obs.to)} ({obs.seconds}s).</p>{obs.contracts.map(c=><div key={c.side}><h4>{fmt(c.strike)} {c.side}</h4><p>OI change {fmt(c.oi_change)} / premium change {fmt(c.ltp_change)} per unit / IV change {fmt(c.iv_change)} percentage points.</p><p>Volume added {fmt(c.volume?.added)} / previous interval {fmt(c.volume?.previous_added)}. Rate: {c.volume?.trend||'UNAVAILABLE'} / {fmt(c.volume?.rate_ratio)}x previous.</p><small>{c.volume?.reason}</small></div>)}</>:<p>Recent matched option snapshots unavailable.</p>}
  <p className="muted">OI cannot identify buyers or writers. Volume is option activity in provider units, not spot-index volume. Rate compares adjacent receipt windows; trade/OI update times remain unverified.</p>
 </details>;
}
export default function BuyingWatch({buying={},usable=false}){
 const active=usable&&Boolean(buying.signal);
 return <div className="buyingWatch"><h4>Options buying conditions / {active?buying.signal:'WAIT'}</h4>
  <p>{active?buying.reasons?.join(' '):'Fresh live inputs required for the combination assessment.'}</p>
  {active&&['CE WATCH','PE WATCH'].includes(buying.signal)&&(()=>{const lines=planLines({side:buying.signal.slice(0,2),...(buying.setup||{}),break_even:buying.entry_risk?.status==='OK'?{...buying.entry_risk,holding_minutes:buying.entry_risk.inputs?.holding_minutes}:null});return <ul className="watchPlan"><li>{lines.trigger}</li><li>{lines.cancel}</li><li>{lines.next}</li><li>{lines.breakEven}</li></ul>;})()}
  {active&&buying.cautions?.map(c=><p key={c} className="muted"><b>Caution:</b> {c}</p>)}
  {active&&buying.metrics&&<p>5m ADX {fmt(buying.metrics.adx14)} / RSI {fmt(buying.metrics.rsi14)} / ATR {fmt(buying.metrics.atr14)}</p>}
  {active&&<GreekReview review={buying.greek_review}/>}
  {active&&<><details><summary>Why this assessment?</summary><ul>{buying.checks?.map(c=><li key={c.name}><b>{c.passed?'Pass':'Wait'} / {c.name}</b>{!c.passed&&`: ${c.reason}`}</li>)}</ul></details><OptionActivity buying={buying}/></>}
  {buying.history&&<details><summary>Setup history: how past CE/PE watches turned out</summary>{historyLines(buying.history).map(t=><p key={t}>{t}</p>)}<p className="muted">Measured 30 minutes after each watch on this index. Option result is per unit before charges. Missed checks are unknown, not counted.</p></details>}
  <p className="muted">Intraday watch only. DEMA lines reuse the same price data. Price direction alone cannot establish that an option is a good buy; IV, time decay, spreads and your risk budget also matter.</p>
 </div>;
}
