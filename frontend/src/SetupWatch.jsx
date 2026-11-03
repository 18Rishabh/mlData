import React from 'react';
import {formatPrice as fmt,formatTimestamp,setupHeading} from './presentation.mjs';
export default function SetupWatch({setups=[],usable,symbol,research}){
 return <section className="card setupWatch" aria-label="Setup watch">
 <div className="tableHeader"><div><span className="eyebrow">{symbol} / SETUP WATCH</span><h3>Directional setups</h3></div><span className="pill">Experimental rules / 5 min</span></div>
 <p className="muted">Two completed 5-minute closes confirm a setup. Confirmation is not a prediction.</p>
 {!usable?<p className="warning">Live setups paused: fresh, complete data is required.</p>:!setups.length?<p className="muted">Waiting for enough completed candles and reference levels.</p>:
 <div className="setupGrid">{setups.map(s=><article key={s.id} className={'alert setupCard '+s.state.toLowerCase()}>
 <div className="tableHeader"><span className="eyebrow">{s.level_name}</span><span className="pill">{s.state.replaceAll('_',' ')}</span></div>
 <h3>{setupHeading(s)}</h3><dl className="metrics"><dt>Buffered trigger</dt><dd>{fmt(s.trigger)}</dd><dt>Invalidation level</dt><dd>{fmt(s.invalidation)}</dd></dl>
 {s.retest&&<p><b>Retest: {s.retest.status.replaceAll('_',' ')}</b>{s.retest.as_of&&<> / {formatTimestamp(s.retest.as_of)}</>}<br/><small>{s.retest.note}</small></p>}
 <details><summary>Rules, evidence and concerns</summary><p>{s.invalidation_rule}</p><p>Next reference: {s.next_level==null?'Not available':fmt(s.next_level)}</p><ul>{s.evidence.map(e=><li key={e}>{e}</li>)}</ul><ul className="warning">{s.concerns.map(e=><li key={e}>{e}</li>)}</ul><p>Next level is a reference, not a price target. A spot-index setup does not specify an option contract.</p></details>
 <small>Evaluated {formatTimestamp(s.observed_at)}</small>
 </article>)}</div>}
 {research&&<>
 <details><summary>Additional observations and conditional scenarios</summary>{!usable?<p className="warning">Live scenarios withheld until inputs are fresh and complete.</p>:<div className="alerts">{research.breakouts.map(e=><article className="alert" key={e.level}><strong>{e.state} / {e.level} {fmt(e.price)}</strong><p>{e.explanation}</p></article>)}{research.scenarios.map(s=><article className="alert" key={s.title}><strong>{s.title}</strong><p>{s.condition}</p><p className="warning">{s.invalidation}</p></article>)}</div>}</details>
 <details><summary>Rules and interpretation</summary>{research.notes.map(n=><p key={n}>{n}</p>)}</details>
 </>}
 </section>;
}
