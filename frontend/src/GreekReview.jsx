import React from 'react';
import {formatPrice as fmt,formatTimestamp as stamp} from './presentation.mjs';
const exact=v=>typeof v==='number'&&Number.isFinite(v)?Number(v.toFixed(6)).toString():'Unavailable';
export default function GreekReview({review={},label='Current Greeks & IV impact'}){
 review=review||{};
 return <details><summary>{label}</summary>
  {!review.contracts?.length?<p>Fresh Greeks and a matched IV comparison are unavailable.</p>:review.contracts.map(c=><article key={c.side}>
   <h4>{fmt(c.strike)} {c.side} / expiry {c.expiry}</h4><small>Snapshot received {stamp(c.received_at)}; per-contract update time unverified.</small>
   <p><b>IV {fmt(c.iv)}% / {c.iv_state}</b> / change {fmt(c.iv_change_pp)} percentage points.</p>
   {c.window_from&&<p>Compared {stamp(c.window_from)} to {stamp(c.window_to)}; previous IV {fmt(c.previous_iv)}%.</p>}
   <ul>
    <li><b>Delta {exact(c.delta)}:</b> a +1 underlying point move has a local premium effect of {fmt(c.effects?.underlying_up_one)}/unit. PE delta is normally negative.</li>
    <li><b>Gamma {exact(c.gamma)}:</b> delta changes by about {exact(c.effects?.delta_change_up_one)} per +1 underlying point; directional sensitivity changes as price moves.</li>
    <li><b>Theta {exact(c.theta)}:</b> a negative value indicates time-decay drag. The provider time unit is unverified; this is not a verified daily or 5-minute loss.</li>
    <li><b>Vega {exact(c.vega)}:</b> +1 IV percentage point gives about {fmt(c.effects?.iv_up_one_pp)}/unit; -1 point gives {fmt(c.effects?.iv_down_one_pp)}/unit, holding other inputs fixed.</li>
   </ul>
   {c.iv_only_sensitivity!=null&&<p>Current vega × observed IV change: {fmt(c.iv_only_sensitivity)}/unit, magnitude {fmt(c.iv_sensitivity_pct_of_ask)}% of ask. This sensitivity estimate does not explain or predict the actual premium change.</p>}
   <p><b>{c.buying_ok?'IV shock screen passed':'WAIT / Greek or IV concern'}:</b> {c.reasons?.join(' ')}</p>
  </article>)}
  <p className="muted">IV rising generally helps an existing bought option, but a new buyer may pay an inflated premium. IV falling can hurt both bought CE and PE. No IV percentile is available to establish cheap/expensive premiums. Greeks change with price, IV and time; large moves need full repricing. Rho is not supplied by this feed.</p>
  <p className="muted">Experimental caution rules: at least 1 IV percentage point or 10% relative IV change within the matched window, or vega × IV-change magnitude at least 5% of ask. These limits are not validated optimal thresholds.</p>
 </details>;
}
