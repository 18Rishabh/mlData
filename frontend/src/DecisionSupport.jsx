import React from 'react';
import {ArrowUpRight,Calculator,ShieldAlert} from 'lucide-react';
import {formatNumber as fmt} from './presentation.mjs';

export default function DecisionSupport({data,usable,onNavigate}){
 const market=data?.market;
 const setups=data?.research?.setups||[];
 const activeSetups=setups.filter(setup=>!['INVALIDATED','CLOSED'].includes(setup.state));
 return <section className="decisionPage">
  <div className="pageIntro"><span className="eyebrow">DECISION SUPPORT / INFORMATIONAL</span><h2>Market context</h2><p>Separate evidence cards for research. No order placement, guaranteed forecast or personal investment advice.</p></div>
  <div className="decisionGrid">
   <article id="context-evidence" tabIndex="-1" className="card decisionCard jumpTarget"><div className="decisionCardIcon"><ArrowUpRight size={20}/></div><span className="eyebrow">MARKET CONTEXT</span><h3>Current market context</h3><p className="decisionSignal">{usable&&market?market.regime:'No assessment'}</p><dl className="decisionFacts"><div><dt>Rule context</dt><dd>{usable&&market&&market.score!=null?`${market.score > 0 ? '+' : ''}${fmt(market.score,0)} EMA / RSI score`:'Unavailable'}</dd></div><div><dt>Active setups</dt><dd>{usable?activeSetups.length:'Unavailable'}</dd></div><div><dt>Evidence</dt><dd>{usable?'Fresh verified inputs':'Stale or incomplete inputs'}</dd></div></dl><p className="muted">Use the Overview chart for the actual setup condition and invalidation. This is context, not a buy, sell or hold instruction.</p><button className="textButton" onClick={()=>onNavigate('overview')}>Open market overview <ArrowUpRight size={16}/></button></article>
   <article id="context-valuation" tabIndex="-1" className="card decisionCard jumpTarget"><div className="decisionCardIcon"><Calculator size={20}/></div><span className="eyebrow">FUNDAMENTALS</span><h3>Valuation snapshot</h3><p className="decisionSignal">Awaiting verified company data</p><p>A real valuation model needs dated revenue, earnings, book value, debt, cash flow and share-count inputs. The current app does not have a trustworthy fundamentals feed, so no fair value or target price is shown.</p><p className="muted">When added, this card will show source timestamps, assumptions, peer or historical ranges and an uncertainty band rather than a single precise target.</p><button className="textButton" onClick={()=>onNavigate('news')}>Open company research <ArrowUpRight size={16}/></button></article>
  </div>
  <aside className="decisionNotice"><ShieldAlert size={18}/><p><strong>Data boundary:</strong> missing, stale or simulated inputs withhold the trading context. Headline attention is not a valuation input.</p></aside>
 </section>;
}
