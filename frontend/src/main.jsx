import PaperTrading from './PaperTrading';
import PriceChange from './PriceChange';
import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Activity,Layers,History as HistoryIcon,Bell,BookOpen,ArrowUpRight,Newspaper,Scale,Menu} from 'lucide-react';
import {API,readJson,useDashboard} from './useDashboard';
import {Research,History} from './Research';
import Overview from './Overview';
import MarketPulse from './MarketPulse';
import MarketNow,{Freshness,WhatChanged} from './MarketNow';
import MarketAssessment from './MarketAssessment';
import RecordedAnalysis from './RecordedAnalysis';
import Notifications from './Notifications';
import Options from './Options';
import Learn from './Learn';
import DecisionSupport from './DecisionSupport';
import {formatPrice as fmt,formatNumber,formatTimestamp as stamp,regularHours} from './presentation.mjs';
import './styles.css';
import {initialNavigation} from './deskNavigation.mjs';
const pages=[['overview','Overview',Activity],['options','Options',Layers],['news','News',Newspaper],['decision','Context',Scale],['history','History',HistoryIcon],['alerts','Alerts',Bell],['learn','Learn',BookOpen],['paper','Paper Trading',BookOpen]];

function App(){
 const [symbol,setSymbol]=useState(()=>initialNavigation(window.location.search).symbol),[page,setPage]=useState(()=>initialNavigation(window.location.search).page),[now,setNow]=useState(Date.now());
 const [more,setMore]=useState(false);
 const [context,setContext]=useState(null),[unread,setUnread]=useState(0);
 const [guided,setGuided]=useState(()=>{try{return localStorage.getItem('desk-guided')!=='false';}catch{return true;}});
 const {data,error,loading}=useDashboard(symbol);
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);
 useEffect(()=>{if(page==='learn'&&window.location.hash==='#telegram-alert-guide'){const id=requestAnimationFrame(()=>document.getElementById('telegram-alert-guide')?.scrollIntoView({block:'start'}));return()=>cancelAnimationFrame(id);}},[page]);
 useEffect(()=>{const c=new AbortController();fetch(API+'/api/v1/context',{signal:c.signal}).then(readJson).then(setContext).catch(()=>{});return()=>c.abort();},[]);
 const quality=data?.quality,market=data?.market;
 const quoteAge=quality?.quote_source_at?(now-Date.parse(quality.quote_source_at))/1000:null;
 const chainAge=quality?.chain_received_at?(now-Date.parse(quality.chain_received_at))/1000:null;
 const usable=Boolean(quality?.usable_for_analysis&&quoteAge!=null&&quoteAge<=15&&quoteAge>=-5&&chainAge!=null&&chainAge<=15&&chainAge>=-5&&data?.provider!=='mock'&&!error);
 const status=error?'Connection issue':!data?'Connecting':data.provider==='mock'?'Simulated data':usable?'Live inputs verified':!regularHours(now)?'Outside regular hours':'Live analysis paused';
 function navigate(value){setMore(false);setPage(value);requestAnimationFrame(()=>document.getElementById('workspace')?.focus({preventScroll:true}));window.scrollTo({top:0,behavior:'instant'});}
 function toggleGuide(){setGuided(v=>{try{localStorage.setItem('desk-guided',String(!v));}catch{}return !v;});}
 return <main className="shell">
 <a className="skipLink" href="#workspace">Skip to analysis</a>
 <header className="appHeader"><div className="brand"><span className="brandIcon"><Activity size={22}/></span><div><b>Index Desk</b><span>Observe. Understand. Decide.</span></div></div><div className="headerActions"><span className="provider">{(data?.provider||context?.provider||'CONNECTING').toUpperCase()}</span><button onClick={toggleGuide} aria-pressed={guided}>{guided?'Guided view on':'Guided view off'}</button></div></header>
 <Overview symbol={symbol} onSelect={setSymbol} now={now} dashboard={data} dashboardError={error}/>
 <nav className="workspaceNav" aria-label="Workspace">{pages.map(([key,label,Icon])=><button className={['history','learn','decision','paper'].includes(key)?'secondaryNav':undefined} key={key} aria-current={page===key?'page':undefined} onClick={()=>navigate(key)}><Icon size={18} aria-hidden="true"/><span>{label}</span>{key==='alerts'&&unread>0&&<span className="badge">{unread}</span>}</button>)}<button className="moreNav" aria-current={['history','learn','decision','paper'].includes(page)?'page':undefined} aria-expanded={more} aria-controls="more-pages" onClick={()=>{setMore(v=>!v);window.scrollTo({top:0,behavior:'instant'});}}><Menu size={18} aria-hidden="true"/><span>More</span></button></nav>
 {more&&<section id="more-pages" className="card morePages" aria-label="More pages"><div className="tableHeader"><h2>Explore more</h2><button onClick={()=>setMore(false)}>Close</button></div>{[['paper','Paper Trading','Review offline paper experiment reports.'],['history','Recent sessions','Review completed sessions and recorded setups.'],['learn','Learn the basics','Understand market terms in plain language.'],['decision','Market context','Review supporting context and research availability.']].map(([key,title,description])=><button key={key} onClick={()=>navigate(key)} aria-current={page===key?'page':undefined}><strong>{title}</strong><span>{description}</span></button>)}</section>}
 <div id="workspace" tabIndex="-1">
 {error&&<p className="error" role="alert">{error} / Updates retry automatically.</p>}
 {['overview','options','decision'].includes(page)&&<div className={'dataBanner '+(usable?'ready':'')}><span className="statusDot"/><strong>{status}</strong><span className="muted">{quality?'Quote '+stamp(quality.quote_source_at):'Waiting for the market provider'}</span><details><summary>Data health</summary>{error&&<p className="warning" role="alert">{error} / Retrying automatically.</p>}<Freshness quality={quality} now={now}/><p>Chain received: {stamp(quality?.chain_received_at)}</p><p>Last closed candle: {stamp(quality?.candle_at)}</p>{quality?.issues.map(i=><p key={i}>{i}</p>)}<p className="muted">Regular hours use a weekday schedule, not an exchange holiday calendar. Outside fresh data, values are historical context.</p></details></div>}
 <div hidden={page!=='alerts'}><Notifications onUnread={setUnread}/></div>
 {page==='learn'&&<Learn/>}
 {page==='paper'&&<PaperTrading/>}
 {page==='news'&&<MarketPulse/>}
 {page==='decision'&&<DecisionSupport data={data} usable={usable} onNavigate={navigate}/>}
 {page==='history'&&<><History symbol={symbol}/><RecordedAnalysis key={'journal-'+symbol} symbol={symbol} kind="journal"/></>}
 {page==='overview'&&<><section className="hero"><div><span className="eyebrow">{symbol} / MARKET OVERVIEW</span><h1>{market?fmt(market.spot):'Connecting to market'} <PriceChange change={market?.change} percent={market?.change_pct}/></h1><p>Change versus previous close{!usable?' / last available snapshot':''}</p></div><button className="textButton" onClick={()=>navigate('alerts')}>Open alert centre <ArrowUpRight size={16}/></button></section>
 <MarketAssessment view={data?.research?.market_view} usable={usable} now={now}/>
 {!data?.research?.market_view?.version&&<MarketNow research={data?.research} usable={usable}/>}
 {data?.research?<Research research={data.research} options={data.options} symbol={symbol} usable={usable} guided={guided}/>:<section className="card emptyState" role="status"><Activity size={30}/><h2>{loading?'Preparing your market view':'Market data is unavailable'}</h2><p>{error||'The chart and indicators will appear after a valid response. You can still open History, Alerts or Learn.'}</p></section>}
 <WhatChanged key={symbol} symbol={symbol} research={data?.research} usable={usable}/>
 {market&&!guided&&<section className="card"><h3>Experimental legacy rule score</h3><p className="big">{usable?formatNumber(market.score,0):'Unavailable'} <small>/ -60 to +60</small></p><p className="muted">EMA / RSI rule output. This is not a success probability.</p></section>}</>}

 {page==='options'&&(data?.options?<Options key={symbol} usable={usable} options={data.options} research={data.research} guided={guided}/>:<section className="card emptyState"><h2>Waiting for the option chain</h2><p>{error||'A valid provider response is required. Updates retry automatically.'}</p></section>)}
 {page==='options'&&<RecordedAnalysis key={'timeline-'+symbol} symbol={symbol} kind="contract-timeline"/>}
 </div><footer>Quotes poll every 5 seconds after each response. Completed candles update separately. Decision support / no order placement.</footer>
 </main>;
}
createRoot(document.getElementById('root')).render(<App/>);
