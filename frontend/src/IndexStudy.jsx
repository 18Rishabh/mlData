import React from 'react';
import {formatNumber,formatTimestamp} from './presentation.mjs';
const points=value=>value===null?'Unavailable':`${formatNumber(value)} pts`;
const statuses={signal:'Signal observed',no_signal:'No signal',pending:'Session incomplete',unavailable:'Insufficient data',measured:'Measured',missing_bars:'Missing later bars',session_censored:'Beyond session close'};
export default function IndexStudy({report}){
 return <div className="paperReport">
 <p className="warning">{report.data_kind==='SYNTHETIC'?'SYNTHETIC TEST DATA - not market performance':'IMPORTED HISTORICAL BAR STUDY - source and results not independently verified'}</p>
 <h3>{report.symbol} / historical setup outcomes</h3>
 <p>These are index-point observations, not option returns, trade profits or win probabilities. Positive directional points mean the index moved in the signal direction; negative means it moved against it.</p>
 <div className="studyCoverage" aria-label="Study coverage"><span><b>{report.sessions.length}</b>Supplied sessions</span><span className="measuredCoverage"><b>{report.session_coverage.signal||0}</b>With a signal</span><span><b>{report.session_coverage.no_signal||0}</b>Without a signal</span><span><b>{(report.session_coverage.unavailable||0)+(report.session_coverage.pending||0)}</b>Unavailable / incomplete</span></div>
 <div className="desktopOnly studyComparison"><table><caption>Outcome comparison / index points after confirmation. Only measured windows contribute to medians.</caption><thead><tr><th scope="col">Observation window</th><th scope="col">Coverage</th><th scope="col">Directional move<small>Median / signed</small></th><th scope="col">Favourable move<small>Median excursion</small></th><th scope="col">Adverse move<small>Median excursion</small></th><th scope="col">Missing / beyond close / pending</th></tr></thead><tbody>{['5','15','30'].map(h=>{const value=report.summary[h];return <tr key={h}><th scope="row">{h} minutes</th><td>{value.measured} / {report.session_coverage.signal||0}</td><td className={value.median_directional_points===null?'missingValue':value.median_directional_points>0?'up':value.median_directional_points<0?'down':'neutral'}>{points(value.median_directional_points)}</td><td>{points(value.median_favourable_points)}</td><td>{points(value.median_adverse_points)}</td><td>{value.coverage.missing_bars||0} / {value.coverage.session_censored||0} / {value.coverage.pending||0}</td></tr>})}</tbody></table></div>
 <div className="paperTrades mobileOnly">{['5','15','30'].map(h=>{const value=report.summary[h];return <article key={h}>
 <strong>{h} minutes after confirmation</strong><p>{value.measured} measured of {report.session_coverage.signal||0} signals</p>
 <dl><div><dt>Median directional movement</dt><dd>{points(value.median_directional_points)}</dd></div><div><dt>Median favourable excursion</dt><dd>{points(value.median_favourable_points)}</dd></div><div><dt>Median adverse excursion</dt><dd>{points(value.median_adverse_points)}</dd></div></dl>
 <p>{value.coverage.missing_bars||0} missing-bar windows · {value.coverage.session_censored||0} beyond close · {value.coverage.pending||0} pending</p>
 </article>})}</div>
 <details><summary>How this study works</summary><p>{report.rule}</p><p>Favourable excursion is the largest move in the signal direction. Adverse excursion is the largest move against it. Both use candles after confirmation; the confirmation candle's earlier highs and lows are excluded.</p>
 <p>Dataset: {report.source.name}. Retrieved: {formatTimestamp(report.source.retrieved_at)}. Study cutoff: {formatTimestamp(report.as_of)}.</p>
 <p>Rule version: {report.strategy_version}. {report.excluded_unclosed_bars} candles excluded because they were not closed at the cutoff. Historical candle availability is assumed at bar end.</p>
 {report.limitations.map((value,i)=><p key={i}>{value}</p>)}<p>Imported statistics are displayed without independently recalculating them in this viewer.</p></details>
 <details><summary>Session observations ({report.sessions.length})</summary><div className="paperTrades">{report.sessions.slice(0,200).map(row=><article key={row.date}>
 <strong>{row.date} / {statuses[row.status]}</strong><p>{row.completed_bars} of {row.expected_bars} session candles available</p>
 {row.status==='signal'?<><p>{row.direction} confirmed {formatTimestamp(row.signal_at)} at index {formatNumber(row.reference_close)}</p>{['5','15','30'].map(h=><p key={h}>{h}m: {row.horizons[h].status==='measured'?points(row.horizons[h].directional_points):statuses[row.horizons[h].status]||'Pending'}</p>)}</>:<p>{row.reason.replaceAll('_',' ')}</p>}
 </article>)}</div>{report.sessions.length>200&&<p>Showing the first 200 sessions; totals cover all imported sessions.</p>}</details>
 </div>;
}
