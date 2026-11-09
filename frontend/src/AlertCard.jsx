import React from 'react';
import {Activity,ArrowUpRight,ArrowDownRight,Clock3,CheckCheck,ChartNoAxesCombined,Info,PauseCircle,ShieldCheck,ShieldAlert,Target,ChevronRight,Send,FileText} from 'lucide-react';
import {alertHelp,formatPrice,formatTimestamp} from './presentation.mjs';
import {groupLevelEvents,levelState,shortObservation,finiteNumber} from './alertPresentation.mjs';
import {LevelReferences} from './LevelWatch';
import GreekReview from './GreekReview';
import {RecordedAssessment} from './MarketAssessment';

function EventBadge({state}){
 const value=levelState(state),Icon=value.direction==='up'?ArrowUpRight:value.direction==='down'?ArrowDownRight:Info;
 return <span className={`observationBadge ${value.tone}`}><Icon size={14} aria-hidden="true"/>{value.label}</span>;
}

export function LevelObservations({watch={}}){
 const groups=groupLevelEvents(watch.events);
 return <div className="levelObservations">
 {groups.length?<><div className="observationIntro"><ChartNoAxesCombined size={17} aria-hidden="true"/><span><b>{groups.reduce((n,g)=>n+g.rows.length,0)} recorded changes</b> across {groups.length} {groups.length===1?'timeframe':'timeframes'}</span></div>
 <div className="observationFrames">{groups.map(group=><section key={group.minutes??'unknown'} className="observationFrame">
 <header><span className="timeframeToken"><Clock3 size={14} aria-hidden="true"/>{group.minutes===null?'Timeframe unavailable':`${group.minutes} min`}</span><span>Completed candle</span></header>
 <p className="frameTakeaway">{group.summary}</p>
 <div className="observationTable"><table><caption>{group.minutes===null?'Recorded':`${group.minutes}-minute`} reference changes. Levels are reference values, not entry prices.</caption><thead><tr><th scope="col">Reference</th><th scope="col">What happened</th><th scope="col">Level</th></tr></thead><tbody>{group.rows.map((row,i)=><tr key={i}><th scope="row">{typeof row.name==='string'?row.name:'Unavailable'}</th><td><EventBadge state={row.state}/></td><td>{finiteNumber(row.price)?formatPrice(row.price):<span className="missingObservation">Unavailable</span>}</td></tr>)}</tbody></table></div>
 <details className="eventMeaning"><summary><Info size={14} aria-hidden="true"/>What does this mean?</summary>{group.states.map((state,i)=><div key={i}><strong>{levelState(state).label}</strong><p>{levelState(state).meaning}</p></div>)}</details>
 </section>)}</div><p className="observationCaution">Arrows show where price finished relative to a line. They are not buy/sell signals or confirmation of the whole trend.</p></>:<p className="muted">No structured line changes are available. Open the original message below.</p>}
 {Array.isArray(watch.iv_events)&&watch.iv_events.length>0&&<div className="recordedIv"><h4><ShieldAlert size={16} aria-hidden="true"/>Recorded IV changes</h4>{watch.iv_events.map((row,i)=><div key={i}><span>{row.side||'Side unavailable'} / strike {formatPrice(row.strike)}</span><strong>{row.state||'State unavailable'}</strong></div>)}<p>IV can affect both bought calls and puts; direction alone does not determine the option return.</p></div>}
 </div>;
}

export default function AlertCard({event,read=false,onRead}){
 const fallbackTitles={'INDICATOR UP':'Upward indicator observation','INDICATOR DOWN':'Downward indicator observation'};
 const help=alertHelp[event.kind]||{title:fallbackTitles[event.kind]||event.kind,why:'A configured condition changed.',check:'Review the chart and data freshness.'};
 const isLevel=event.kind==='LEVEL WATCH';
 const Icon=isLevel?ChartNoAxesCombined:event.kind==='SETUP CONFIRMED'?ShieldCheck:event.kind==='SETUP INVALIDATED'?ShieldAlert:Activity;
 const buying=event.buying_watch,signal=buying?.signal;
 const reasons=Array.isArray(buying?.reasons)?buying.reasons:[];
 const view=event.market_view;
 return <article data-category={event.kind} className={`alert eventCard structuredAlert ${!read?'unread':''}`}>
 <header className="alertCardHeading"><span className="alertTypeIcon"><Icon size={21} aria-hidden="true"/></span><div><div className="alertIdentity"><strong>{event.symbol}</strong><span className="historicalToken">Recorded snapshot</span></div><time dateTime={event.observed_at}>{formatTimestamp(event.observed_at)}</time></div><span className={'readBadge '+(read?'isRead':'')}>{read?<CheckCheck size={12} aria-hidden="true"/>:<span className="unreadDot"/>}{read?'Read':'Unread'}</span></header>
 <h3>{isLevel?'Price & reference changes':help.title}</h3>
 {signal&&<div className={`recordedSignal ${signal==='WAIT'?'waitSignal':'watchSignal'}`}><div>{signal==='WAIT'?<PauseCircle size={19} aria-hidden="true"/>:<Target size={19} aria-hidden="true"/>}<span><small>OPTION CHECK / AT ALERT TIME</small><strong>{signal}</strong></span></div><p>{signal==='WAIT'?'The recorded option checks did not qualify for a directional watch.': 'A recorded watch, not an instruction to enter.'}</p>{reasons.length>0&&<details><summary>Why this status?</summary><ul>{reasons.map((reason,i)=><li key={i}>{reason}</li>)}</ul></details>}</div>}
 {isLevel?<LevelObservations watch={event.level_watch||{}}/>:<>
 <p className="alertTakeaway">{event.pattern?.message||shortObservation(event.message)}</p>
 <p className="observationCaution">Recorded observation only; this is not an entry recommendation.</p>
 {view?.status==='READY'&&<div className="recordedFacts"><div><span>Context at alert time</span><strong>{view.direction==='UP'?'Upward':view.direction==='DOWN'?'Downward':'Mixed / unclear'}</strong></div><div><span>Phase</span><strong>{view.phase||'Unavailable'}</strong></div><div><span>Evidence confidence</span><strong>{view.confidence||'Unavailable'}</strong></div></div>}
 {event.setup&&<div className="recordedFacts"><div><span>Trigger reference</span><strong>{formatPrice(event.setup.trigger)}</strong></div><div><span>Invalidation reference</span><strong>{formatPrice(event.setup.invalidation)}</strong></div></div>}
 {event.pattern&&<div className="recordedPattern"><h4>{event.pattern.title}</h4><span className="historicalToken">{event.pattern.minutes} min / {event.pattern.stage?.replaceAll('_',' ')}</span><div><strong>Evidence</strong><ul>{event.pattern.evidence?.map((line,i)=><li key={i}>{line}</li>)}</ul></div><div className="patternNext"><strong>Watch next</strong><p>{event.pattern.next_check}</p></div>{event.pattern.invalidation&&<div><strong>Invalidation</strong><p>{event.pattern.invalidation}</p></div>}{event.pattern.cautions?.map((line,i)=><p className="warning" key={i}>{line}</p>)}</div>}
 </>}
 {event.level_watch&&<div className="alertReferences"><h4>Reference levels at alert time</h4><LevelReferences watch={event.level_watch}/></div>}
 <div className="alertNextCheck"><ChevronRight size={18} aria-hidden="true"/><div><strong>What to check next</strong><p>{help.check}</p></div></div>
 <div className="alertDetails"><details><summary><FileText size={15} aria-hidden="true"/>Original message & context</summary><p>{event.message||'No original message recorded.'}</p><h4>Why this was recorded</h4><p>{help.why}</p><p>Historical observation only. The latest dashboard is a separate snapshot.</p></details>
 {buying&&<GreekReview review={buying.greek_review} label="At alert time: Greeks & IV"/>}
 <RecordedAssessment view={view}/></div>
 <footer className="alertCardFooter"><span>{event.delivery==='telegram_sent'?<Send size={13} aria-hidden="true"/>:<FileText size={13} aria-hidden="true"/>}{event.delivery==='telegram_sent'?'Sent to Telegram':'Recorded in dashboard'}</span><button onClick={onRead} disabled={read}><CheckCheck size={14} aria-hidden="true"/>{read?'Read':'Mark read'}</button></footer>
 </article>;
}
