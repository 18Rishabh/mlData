import React,{useState} from 'react';

const labels={COMPLETE_PREFIX:'Full pilot window',MISSING_ALL_BARS:'No pilot bars',PARTIAL_PREFIX:'Partial pilot window',SCHEDULED_HOLIDAY_NO_BARS:'Scheduled holiday',HOLIDAY_DATA_CONFLICT:'Holiday / data conflict',SCHEDULED_REGULAR:'Regular in annual schedule',SCHEDULED_HOLIDAY:'Holiday in annual schedule',UNVERIFIED_YEAR:'Calendar year unverified'};
export default function StockDataAudit({audit}){
 const [filter,setFilter]=useState('issues');
 if(!audit)return <p className="warning">Data-quality evidence is unavailable. Check the server before running a study.</p>;
 const s=audit.summary,rows=audit.sessions.filter(r=>filter==='all'||r.coverage!=='COMPLETE_PREFIX'||r.calendar_status==='UNVERIFIED_YEAR');
 return <section className="stockDataAudit" aria-label="Historical data quality"><span className="stockEyebrow">CHECK THE DATA FIRST</span><h3>What is ready, what needs checking</h3><p>Checks use the server's reviewed annual schedule. Complete candles do not verify prices or qualify trading.</p>
 <div className="stockAuditCounts">{[['Full pilot windows',s.COMPLETE_PREFIX],['Missing / partial',s.MISSING_ALL_BARS+s.PARTIAL_PREFIX],['Scheduled holidays',s.SCHEDULED_HOLIDAY_NO_BARS],['Calendar / data conflicts',s.HOLIDAY_DATA_CONFLICT]].map(([label,count])=><article key={label}><strong>{count}</strong><span>{label}</span></article>)}</div>
 <p className="stockBoundary">Historical identity and price adjustments: unverified. Calendar: annual schedule only; later exchange amendments need review.</p>
 <details><summary>Review dates and next steps</summary><label className="stockSessionPicker">Dates to inspect<select aria-label="Dates to inspect" value={filter} onChange={e=>setFilter(e.target.value)}><option value="issues">Needs checking or scheduled holiday</option><option value="all">All declared dates</option></select></label>
 <div className="stockAuditDates">{rows.length?rows.map(r=><article key={r.date}><b>{r.date}</b><span>{labels[r.coverage]||r.coverage}</span><small>{labels[r.calendar_status]||r.calendar_status}{r.holiday?' / '+r.holiday:''}</small><small>{r.observed_prefix_bars}/72 pilot bars; {r.outside_prefix_bars} outside the pilot window</small>{r.first_missing_at&&r.coverage!=='SCHEDULED_HOLIDAY_NO_BARS'&&<small>First missing: {r.first_missing_at}</small>}</article>):<p>No declared-date candle gaps found. Identity, adjustments and calendar amendments still need verification.</p>}</div>
 {s.unverified_calendar_dates>0&&<p className="warning">{s.unverified_calendar_dates} dates have no reviewed annual calendar.</p>}
 {audit.omitted_dates.length>0&&<div className="stockAuditOmissions"><h4>Omitted weekday candidates ({audit.omitted_dates.length})</h4><p>These are inside the declared span and are not included in the study or holdout.</p>{audit.omitted_dates.map(r=><p key={r.date}>{r.date} / {labels[r.calendar_status]||r.calendar_status}{r.holiday?' / '+r.holiday:''}</p>)}</div>}
 <h4>Next checks</h4><ol>{audit.next_actions.map(text=><li key={text}>{text}</li>)}</ol>
 <p>Schedule: {audit.calendar.circular}, published {audit.calendar.published}; reviewed {audit.calendar.reviewed_on}. <a href="https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf" target="_blank" rel="noreferrer">Read the NSE circular</a></p>
 <p>Security ID {audit.identity.security_id}; ISIN {audit.identity.isin}. Uploaded verification statements do not establish independent evidence.</p>
 {audit.limits.map(text=><p className="muted" key={text}>{text}</p>)}<p className="stockAuditHash">Calendar fingerprint: {audit.calendar.sha256}</p>
 </details><p className="muted">The audit keeps every declared date and the original chronological split. A scheduled holiday is annotated; it is not silently removed or converted to a zero return.</p></section>;
}
