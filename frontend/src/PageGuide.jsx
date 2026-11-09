import React from 'react';
import {Activity,Layers,Newspaper,Scale,History,Bell,BookOpen,FlaskConical,ArrowDown,Compass,ShieldCheck,Clock3,ChartNoAxesCombined} from 'lucide-react';
import {formatPrice} from './presentation.mjs';
import PriceChange from './PriceChange';

export const pageGuides={
 'server-paper':{title:'Server paper trading',icon:ShieldCheck,tone:'mint',description:'Practice with virtual money on the server. Review positions, costs and the evidence while real orders stay disabled.',scope:'NSE cash / virtual money only',steps:[['paper-intro','Understand the simulator','Learn what runs on the server and its limits.'],['stocks-paper','Monitor your run','Inspect virtual cash, positions and recorded events.'],['paper-session-config','Configure deliberately','Set a dated virtual session and confirm assumptions.']]},
 charts:{title:'Chart alerts',icon:ChartNoAxesCombined,tone:'mint',description:'Zoom and pan the candles, switch to a clear level view, then read what the evidence says.',scope:'Selected index / closed candles',steps:[['chart-controls','Choose the view','Switch timeframe, clean candles or levels.'],['chart-display','Zoom and pan','Inspect a full session or recent candles.'],['chart-explanation','What it says','Read trend, level evidence and limitations below the chart.']]},
 overview:{title:'Market overview',icon:Activity,tone:'mint',description:'Understand the direction, inspect the chart, then check the setup conditions.',scope:'Selected index',steps:[['overview-context','Market context','Start with the evidence and conflicting signals.'],['overview-analysis','Chart & setups','Check completed candles, levels and invalidation.'],['overview-changes','What changed','See changes since this page established a baseline.']]},
 options:{title:'Options workspace',icon:Layers,tone:'blue',description:'Compare the same expiry and strike. Read risk and liquidity before interpreting positioning.',scope:'Selected index',steps:[['options-positioning','Positioning','Read the expiry and call / put context.'],['options-risk','Risk & liquidity','Check spreads, missing inputs and scenario assumptions.'],['options-chain','Compare the chain','Compare calls and puts at the highlighted ATM strike.']]},
 news:{title:'News & market events',icon:Newspaper,tone:'amber',description:'Separate the original headline, its possible relevance and the observed market reaction.',scope:'All markets · use news filters',steps:[['news-guide','How to use news','Follow the short routine and choose useful filters.'],['news-views','Choose your focus','Switch to policy, company results or research.'],['news-headlines','Read the source','Check publication time and open the original link.']]},
 decision:{title:'Market context',icon:Scale,tone:'violet',description:'Keep current price evidence separate from company valuation and unavailable inputs.',scope:'Selected index · valuation separate',steps:[['context-evidence','Price evidence','Check which inputs support the current assessment.'],['context-valuation','Valuation boundary','See which company fundamentals are still unavailable.']]},
 history:{title:'Session history',icon:History,tone:'blue',description:'Review completed sessions and the setup journal with dates and coverage in view.',scope:'Selected index · historical',steps:[['history-sessions','Completed sessions','Compare seven trading sessions before today.'],['history-journal','Setup journal','Review recorded observations, not trade results.']]},
 alerts:{title:'Alert centre',icon:Bell,tone:'amber',description:'Read what changed, its evidence and the next check. Recorded alerts are historical observations.',scope:'All indices · use alert filters',steps:[['alerts-records','Recorded changes','Start here. Filter by index, condition and unread status.'],['alerts-monitoring','Monitoring status','Understand freshness checks and why an alert may be absent.'],['alerts-delivery','Delivery & sound','Check server push separately from this browser’s sound.']]},
 learn:{title:'Learn the essentials',icon:BookOpen,tone:'violet',description:'Build a simple reading routine, then look up a term when you need it.',scope:'Learning · all indices',steps:[['learn-workflow','Reading routine','Follow the short workflow before inspecting details.'],['telegram-alert-guide','Explain an alert','Understand WAIT, confirmation, levels and risk.']]},
 stocks:{title:'Stocks & paper trading',icon:FlaskConical,tone:'mint',description:'Inspect cash-equity evidence, then observe an explicitly configured virtual session.',scope:'Independent NSE cash watchlist',steps:[['stocks-guide','How to use this workspace','Follow research, backtesting and virtual-session instructions.'],['stocks-backtest','Historical test lab','Reserve later sessions and inspect coverage and cost assumptions.'],['stocks-paper','Paper worker','Review virtual positions and readiness evidence; no real orders.']]},
 paper:{title:'Research lab',icon:FlaskConical,tone:'mint',description:'Review an offline study. Keep data coverage, assumptions and measured outcomes together.',scope:'Imported report decides the index',steps:[['paper-import','Open a report','Choose a JSON report stored on your device.'],['paper-result','Read the results','Check the data label and coverage before the numbers.'],['paper-plans','Recorded plan review','Separate prospective observations from offline study results.']]}
};

export function jumpToSection(event,id){
 event.preventDefault();
 const target=document.getElementById(id)||document.querySelector('#workspace .emptyState');
 if(!target)return;
 if(!target.hasAttribute('tabindex'))target.setAttribute('tabindex','-1');
 if(target.tagName==='DETAILS')target.open=true;
 else if(target.firstElementChild?.tagName==='DETAILS')target.firstElementChild.open=true;
 let parent=target.parentElement;
 while(parent){if(parent.tagName==='DETAILS')parent.open=true;parent=parent.parentElement;}
 target.scrollIntoView({block:'start',behavior:'instant'});
 target.focus({preventScroll:true});
}

export default function PageGuide({page,symbol,guided=true,market,usable=false,status='Inputs unverified'}){
 const guide=pageGuides[page]||pageGuides.overview,Icon=guide.icon;
 const selected=['overview','options','history','decision','charts'].includes(page);
 const quote=['overview','options','decision'].includes(page);
 const validSpot=market?.symbol===symbol&&typeof market?.spot==='number'&&Number.isFinite(market.spot)&&market.spot>0;
 return <section className={`workspaceHeading tone-${guide.tone}`} aria-label="Page guide">
 <div className="workspaceTitleRow"><div className="workspaceIdentity"><span className="workspaceIcon"><Icon size={25} aria-hidden="true"/></span><div><span className="eyebrow">YOUR INDEX DESK / {page==='paper'?'OFFLINE RESEARCH':'PERSONAL ANALYTICS'}</span><h1>{guide.title}</h1></div></div>
 <div className="scopeBadges">{selected&&<span className="symbolBadge"><ChartNoAxesCombined size={14} aria-hidden="true"/>{symbol}<small>{symbol==='SENSEX'?'BSE':'NSE'}</small></span>}<span className="scopeLabel">{guide.scope}</span></div></div>
 <p className="workspaceDescription">{guide.description}</p>
 {quote&&<div className="workspaceQuote"><div><span className="quoteLabel">{symbol} / {usable?'verified input snapshot':'last available snapshot'}</span><strong>{validSpot?formatPrice(market.spot):'Unavailable'}</strong>{validSpot&&<PriceChange change={market.change} percent={market.change_pct}/>}</div><span className={'workspaceStatus '+(usable?'verified':'paused')}>{usable?<ShieldCheck size={16} aria-hidden="true"/>:<Clock3 size={16} aria-hidden="true"/>}{status}</span></div>}
 {page==='history'&&<p className="workspaceNote"><Clock3 size={15} aria-hidden="true"/>Today is excluded. Option samples across dates may use different contracts.</p>}
 {guided&&<div className="pageRoute"><div className="pageRouteLabel"><Compass size={16} aria-hidden="true"/><strong>Where to look first</strong><span>Follow the reading order</span></div><nav aria-label="Page reading order" className="readingSteps">{guide.steps.map(([id,title,description],i)=><a href={`#${id}`} key={id} onClick={event=>jumpToSection(event,id)}><span className="stepNumber">{String(i+1).padStart(2,'0')}</span><div><strong>{title}</strong><span>{description}</span></div><ArrowDown size={15} aria-hidden="true"/></a>)}</nav></div>}
 </section>;
}
