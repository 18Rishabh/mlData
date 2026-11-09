import {createServer} from 'vite';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {levelAlert} from './alert-card.fixture.mjs';
import {replayFixture,historicalReportFixture,dataAuditFixture} from './stock-research.fixture.mjs';
const server=await createServer({root:process.cwd(),server:{middlewareMode:true},appType:'custom'});
try{
 const research={frames:[1,5,15].map(minutes=>({minutes,as_of:null,history_complete:false,direction:'WARMING UP',strength:'WARMING UP'})),
  chart_bars:{'1':[],'5':[],'15':[]},chart_emas:{},levels:[],breakouts:[],zones:[],scenarios:[],notes:[],
  option_summary:{leaders:[],pcr:0}};
 const options={symbol:'NIFTY',spot:25000,expiry:'2026-09-22',rows:[{strike:25000,ce_oi:0,pe_oi:null}]};
 const paper=JSON.parse(await readFile(new URL('../../research/paper/replay.synthetic.report.json',import.meta.url),'utf8'));
 const indexStudy=JSON.parse(await readFile(new URL('../../research/paper/index-study.synthetic.report.json',import.meta.url),'utf8'));
 const missingIndex=structuredClone(indexStudy);missingIndex.summary['5'].median_directional_points=null;
 const missingBaseline=structuredClone(paper);missingBaseline.replay.daily_pnl={day:'2026-09-23',baseline_equity:null,equity:'10100',net:null};
 const pattern={key:'BB_RSI_STRETCH_LOW',category:'PATTERN WATCH',stage:'STRETCH',title:'RSI + lower-band stretch',direction:'NEUTRAL',message:'RSI below 24 and close below lower band',next_check:'Wait for recovery',evidence:['RSI 23'],cautions:['Not a reversal'],time:1,known_at:301000,id:'p',description:'Stretch',next:'Wait'};
 const cases=[
  ['/src/DecisionSummary.jsx','default',{usable:false},'DATA BLOCKED'],
  ['/src/DecisionSummary.jsx','default',{usable:true},'market-qualified CE/PE risk plan is not available'],
  ['/src/DecisionSummary.jsx','default',{usable:true},'Receipt time is not exchange time.'],
  ['/src/DecisionSummary.jsx','default',{usable:false,symbol:'NIFTY',status:'Connection issue'},'Connection issue'],
  ['/src/DecisionSummary.jsx','default',{usable:false},'Quote source: Unverified'],
  ['/src/PaperMiniApp.jsx','default',{},'Paper account'],
  ['/src/PaperMiniApp.jsx','default',{},'cannot start, pause or exit a session'],
  ['/src/PaperMiniApp.jsx','PaperCurve',{points:[]},'No paper equity observations recorded yet.'],
  ['/src/StockResearch.jsx','default',{initialStep:'stocks-paper',paperFocus:true},'Practice before risking real money'],
  ['/src/StockResearch.jsx','default',{initialStep:'stocks-paper',paperFocus:true},'Opening this page does not start a run.'],
  ['/src/PageGuide.jsx','default',{page:'server-paper'},'Server paper trading'],
  ['/src/TelegramChart.jsx','default',{},'Interactive chart'],
  ['/src/PageGuide.jsx','default',{page:'charts',symbol:'NIFTY'},'Chart alerts'],
  ['/src/ChartAlerts.jsx','default',{},'Choose a clear view'],
  ['/src/ChartAlerts.jsx','default',{},'Chart unavailable'],
  ['/src/ChartAlerts.jsx','default',{},'Chart explanation unavailable'],
  ['/src/ChartAlerts.jsx','ChartExplanation',{data:{explanation:{trend:'Evidence unavailable',risk:'Not an entry signal'}}},'Evidence unavailable'],
  ['/src/PageGuide.jsx','default',{page:'stocks',symbol:'SENSEX'},'Independent NSE cash watchlist'],
  ['/src/StockGuide.jsx','default',{onChoose:()=>{}},'How to use Stocks &amp; paper'],
  ['/src/StockGuide.jsx','default',{onChoose:()=>{}},'Opening this page or this guide never starts a run.'],
  ['/src/StockGuide.jsx','default',{onChoose:()=>{}},'pause does not close them.'],
  ['/src/StockGuide.jsx','default',{onChoose:()=>{}},'20-date initial observation target does not approve live trading.'],
  ['/src/StockResearch.jsx','default',{},'No cash-equity data requested yet.'],
  ['/src/StockResearch.jsx','StockCandidates',{snapshot:{items:[{symbol:'&lt;TEST&gt;',score:null,status:'BLOCKED',quote:{},supports:[],blockers:['History missing']}]}},'History missing'],
  ['/src/StockResearch.jsx','StockCandidates',{snapshot:{items:[{symbol:'<unsafe>',score:0,status:'WATCH',quote:{},supports:[],blockers:[]}]}},'&lt;unsafe&gt;'],
  ['/src/StockResearch.jsx','StockCandidates',{snapshot:{items:[{symbol:'TCS',score:0,status:'WATCH',quote:{},supports:[],blockers:[]}]}},'0 / 100'],
  ['/src/StockResearch.jsx','StockCandidates',{snapshot:{items:[{symbol:'TCS',score:100,status:'RESEARCH_CANDIDATE',quote:{},supports:[],blockers:[]}]}},'Valuation unavailable.'],
  ['/src/StockResearch.jsx','EquityPaperStatus',{status:{account:null,paper_only:true,assumptions:[]}},'No paper run configured.'],
  ['/src/StockResearch.jsx','EquityReplayReport',{report:replayFixture},'Live execution is not qualified.'],
  ['/src/StockResearch.jsx','EquityReplayReport',{report:replayFixture},'2× fees and slippage'],
  ['/src/StockResearch.jsx','EquityReplayReport',{report:replayFixture},'Unavailable'],
  ['/src/StockResearch.jsx','EquityReplayReport',{report:replayFixture},'Unresolved paper positions or intents remain.'],
  ['/src/StockDataAudit.jsx','default',{audit:null},'Data-quality evidence is unavailable'],
  ['/src/StockDataAudit.jsx','default',{audit:dataAuditFixture},'Scheduled holiday'],
  ['/src/StockDataAudit.jsx','default',{audit:dataAuditFixture},'No pilot bars'],
  ['/src/StockDataAudit.jsx','default',{audit:dataAuditFixture},'Verify &lt;unsafe&gt; uploaded claims.'],
  ['/src/StockDataAudit.jsx','default',{audit:dataAuditFixture},'Historical identity and price adjustments: unverified.'],
  ['/src/StockBacktest.jsx','StudyResults',{report:{...historicalReportFixture,data_audit:dataAuditFixture}},'Calendar fingerprint'],
  ['/src/StockBacktest.jsx','StudyResults',{report:historicalReportFixture},'Later-session holdout'],
  ['/src/StockBacktest.jsx','StudyResults',{report:historicalReportFixture},'The curve stops at the first incomplete session.'],
  ['/src/StockBacktest.jsx','StudyResults',{report:historicalReportFixture},'Unavailable'],
  ['/src/StockBacktest.jsx','PaperQualification',{data:null},'Readiness evidence is unavailable'],
  ['/src/ClearChart.jsx','default',{research,symbol:'NIFTY',usable:false},'Historical snapshot / live interpretation paused'],
  ['/src/ClearChart.jsx','default',{research,symbol:'NIFTY',usable:false},'Compare indicators'],
  ['/src/ChartEventDetails.jsx','default',{events:[{id:'setup',title:'Opening range / INVALIDATED',category:'SETUP',direction:'NEUTRAL',evidence:[],cautions:[]}],selected:'setup'},'<h4 class="">Observation /'],
  ['/src/ChartCandleDetails.jsx','default',{bar:{time:1,close:100,ema20:99,ema50:98,rsi:null,macd:0,macd_signal:1,adx:26,plus_di:38,minus_di:15},frame:'5',overlays:{},usable:false},'RSI unavailable for this candle.'],
  ['/src/ChartCandleDetails.jsx','default',{bar:{time:1,close:100,ema20:99,ema50:98,rsi:61,macd:0,macd_signal:1},frame:'15',overlays:{},usable:true},'Close above EMA20 and EMA50.'],
  ['/src/ChartCandleDetails.jsx','default',{bar:null,frame:'5',overlays:{},usable:false},'No completed candle available.'],
  ['/src/AlertCard.jsx','default',{event:levelAlert},'Price closed above 3 references.'],
  ['/src/AlertCard.jsx','default',{event:levelAlert},'Moves below 2 references did not hold.'],
  ['/src/AlertCard.jsx','default',{event:levelAlert},'77,263.98'],
  ['/src/AlertCard.jsx','default',{event:levelAlert},'Returned above'],
  ['/src/AlertCard.jsx','default',{event:levelAlert},'OPTION CHECK / AT ALERT TIME'],
  ['/src/AlertCard.jsx','default',{event:{...levelAlert,level_watch:null,buying_watch:null}},'No structured line changes'],
  ['/src/AlertCard.jsx','default',{event:{...levelAlert,level_watch:{events:[{minutes:5,name:'<unsafe>',state:'UNKNOWN',price:null}]}}},'&lt;unsafe&gt;'],
  ['/src/AlertCard.jsx','default',{event:{...levelAlert,level_watch:{events:[{minutes:5,name:'DEMA10',state:'CLOSED ABOVE',price:0}]}}},'0.00'],
  ['/src/AlertCard.jsx','default',{event:{kind:'INDICATOR UP',symbol:'NIFTY',message:'A recorded observation.'}},'Upward indicator observation'],
  ['/src/AlertCard.jsx','default',{event:{...levelAlert,kind:'SETUP CONFIRMED',setup:{trigger:100,invalidation:99}}},'Invalidation reference'],
  ['/src/AlertCard.jsx','default',{event:{kind:'PATTERN WATCH',symbol:'NIFTY',pattern:{title:'Pattern example',minutes:15,evidence:['Recorded <evidence>'],next_check:'Wait for the next close',cautions:['Experimental; no validated win rate.']}}},'Experimental; no validated win rate.'],
  ['/src/AlertCard.jsx','default',{event:{kind:'PATTERN WATCH',symbol:'NIFTY',pattern:{title:'Pattern example',minutes:15,evidence:['Recorded <evidence>'],next_check:'Wait for the next close'}}},'Recorded &lt;evidence&gt;'],
  ['/src/AlertCard.jsx','default',{event:{kind:'MARKET VIEW',symbol:'NIFTY',market_view:{status:'READY',direction:'UP',phase:'EARLY WATCH',confidence:'LOW',bullish_score:80,bearish_score:20,coverage:100}}},'Evidence confidence'],
  ['/src/PageGuide.jsx','default',{page:'overview',symbol:'NIFTY',market:{symbol:'NIFTY',spot:25000},status:'Live analysis paused'},'last available snapshot'],
  ['/src/PageGuide.jsx','default',{page:'paper',symbol:'SENSEX'},'Imported report decides the index'],
  ['/src/PageGuide.jsx','default',{page:'news',symbol:'SENSEX'},'All markets'],
  ['/src/PageGuide.jsx','default',{page:'alerts',symbol:'NIFTY'},'All indices'],
  ['/src/PageGuide.jsx','default',{page:'options',symbol:'BANKNIFTY'},'BANKNIFTY'],
  ['/src/PageGuide.jsx','default',{page:'history',symbol:'SENSEX'},'Today is excluded'],
  ['/src/PageGuide.jsx','default',{page:'learn',symbol:'NIFTY'},'Learn the essentials'],
  ['/src/PageGuide.jsx','default',{page:'decision',symbol:'NIFTY'},'Valuation boundary'],
  ['/src/IndexStudy.jsx','default',{report:indexStudy},'NIFTY / historical setup outcomes'],
  ['/src/IndexStudy.jsx','default',{report:indexStudy},'0 pts'],
  ['/src/IndexStudy.jsx','default',{report:missingIndex},'Unavailable'],
  ['/src/IndexStudy.jsx','default',{report:indexStudy},'not option returns'],
  ['/src/NewsAssessment.jsx','default',{assessment:{status:'current',urgency:'High',urgency_score:75,source_confidence:'Medium',direction_confidence:'Unassessed',indices:[{symbol:'NIFTY',direction:'Mixed / unclear'}],stage:'Policy discussion',factors:[{reason:'Equity taxation',points:65}],limits:'Not a probability'}},'High 75/100'],
  ['/src/NewsAssessment.jsx','default',{assessment:{status:'time_unverified',urgency_score:null,source_confidence:'High',indices:[]}},'precise publication time unavailable'],
  ['/src/NewsAssessment.jsx','default',{unavailable:true,assessment:{status:'current',urgency:'High',urgency_score:75,indices:[]}},'Fresh news assessment unavailable'],
  ['/src/NewsAssessment.jsx','default',{historical:true,assessment:{status:'current',urgency:'High',urgency_score:75,indices:[]}},'At discovery: High 75/100'],
  ['/src/NewsCatalysts.jsx','default',{},'No recent qualifying news alerts recorded'],
  ['/src/NewsCatalysts.jsx','default',{items:[{id:'n',title:'FM discusses STT',source:'Test',url:'https://example.com',status:'api_accepted',first_seen:'2026-10-13T09:23:00Z',relevance:{stage:'Policy discussion',reason:'Trading costs'},reaction:{indices:[{symbol:'NIFTY',windows:[{minutes:-5,status:'missing_data'},{minutes:5,status:'measured',percent:0,points:0},{minutes:15,status:'pending'}]}]}}]},'5m after: 0.00% (0.00 pts)'],
  ['/src/NewsCatalysts.jsx','default',{items:[{id:'n',title:'Tax report',relevance:{stage:'Policy discussion'},reaction:{indices:[{symbol:'NIFTY',windows:[{minutes:5,status:'missing_data'}]}]}}]},'5m after: Unavailable'],
  ['/src/GreekReview.jsx','default',{},'Fresh Greeks and a matched IV comparison are unavailable'],
  ['/src/GreekReview.jsx','default',{review:{contracts:[{side:'CE',strike:25000,gamma:.000567,theta:-20,iv:15,effects:{},reasons:[],iv_state:'RAPID IV FALL'}]}},'Gamma 0.000567'],
  ['/src/BuyingWatch.jsx','default',{usable:false},'Options buying conditions / WAIT'],
  ['/src/BuyingWatch.jsx','default',{usable:true,buying:{signal:'CE WATCH',reasons:['Conditions agree'],checks:[]}},'Options buying conditions / CE WATCH'],
  ['/src/BuyingWatch.jsx','OptionActivity',{},'Recent matched option snapshots unavailable'],
  ['/src/DecisionSummary.jsx','default',{usable:true,symbol:'NIFTY',decision:{market_session:{open:false,state:'HOLIDAY',label:'Market closed today: Diwali-Balipratipada (exchange holiday).'},expiry_caution:{text:'Expiry day: option premiums lose time value very fast'},watch_plan:{side:'CE',trigger:25010,invalidation:24980,next_level:25100,break_even:{required_move_points:12,typical_move_points:58,holding_minutes:30},cautions:[]}}},'Market closed today: Diwali-Balipratipada'],
  ['/src/DecisionSummary.jsx','default',{usable:true,symbol:'NIFTY',decision:{market_session:{open:false,state:'HOLIDAY',label:'Market closed today: Diwali-Balipratipada (exchange holiday).'},expiry_caution:{text:'Expiry day: option premiums lose time value very fast'},watch_plan:{side:'CE',trigger:25010,invalidation:24980,next_level:25100,break_even:{required_move_points:12,typical_move_points:58,holding_minutes:30},cautions:[]}}},'Cancel the idea if the index closes below 24,980'],
  ['/src/DecisionSummary.jsx','default',{usable:true,symbol:'NIFTY',decision:{market_session:{open:false,state:'HOLIDAY',label:'Market closed today: Diwali-Balipratipada (exchange holiday).'},expiry_caution:{text:'Expiry day: option premiums lose time value very fast'},watch_plan:{side:'CE',trigger:25010,invalidation:24980,next_level:25100,break_even:{required_move_points:12,typical_move_points:58,holding_minutes:30},cautions:[]}}},'Expiry day: option premiums lose time value very fast'],
  ['/src/DecisionSummary.jsx','default',{usable:true,symbol:'NIFTY',decision:{market_session:{open:false,state:'HOLIDAY',label:'Market closed today: Diwali-Balipratipada (exchange holiday).'},expiry_caution:{text:'Expiry day: option premiums lose time value very fast'},watch_plan:{side:'CE',trigger:25010,invalidation:24980,next_level:25100,break_even:{required_move_points:12,typical_move_points:58,holding_minutes:30},cautions:[]}}},'about 12 points in 30 min'],
  ['/src/BuyingWatch.jsx','default',{usable:true,buying:{signal:'PE WATCH',reasons:['ok'],checks:[],setup:{trigger:25000,invalidation:25040,next_level:24900},entry_risk:{status:'OK',required_move_points:10,typical_move_points:50,inputs:{holding_minutes:30}}}},'Cancel the idea if the index closes above 25,040'],
  ['/src/BuyingWatch.jsx','default',{usable:true,buying:{signal:'CE WATCH',reasons:['ok'],checks:[],cautions:['Thin margin'],history:{sides:{CE:{signals:2,sample_status:'TOO_FEW','30m':{measured:1,index_right_way_share:1,option_profit_share:0,median_option_result_pct:-5}}}}}},'Setup history: how past CE/PE watches turned out'],
  ['/src/BuyingWatch.jsx','default',{usable:true,buying:{signal:'CE WATCH',reasons:['ok'],checks:[],cautions:['Thin margin'],history:{sides:{CE:{signals:2,sample_status:'TOO_FEW','30m':{measured:1,index_right_way_share:1,option_profit_share:0,median_option_result_pct:-5}}}}}},'made money 0 of 1 times'],
  ['/src/BuyingWatch.jsx','default',{usable:true,buying:{signal:'CE WATCH',reasons:['ok'],checks:[],cautions:['Thin margin'],history:{sides:{CE:{signals:2,sample_status:'TOO_FEW','30m':{measured:1,index_right_way_share:1,option_profit_share:0,median_option_result_pct:-5}}}}}},'Thin margin'],
  ['/src/LevelWatch.jsx','default',{research,symbol:'NIFTY',usable:false},'Live interpretation paused'],
  ['/src/LevelWatch.jsx','default',{research,symbol:'SENSEX',usable:true},'DEMA &amp; support / resistance / SENSEX'],
  ['/src/LevelWatch.jsx','LevelReferences',{watch:{support:[{name:'Previous-day low',price:25000}],resistance:[]}},'25,000.00'],
  ['/src/LevelWatch.jsx','LevelReferences',{},'Unavailable'],
  ['/src/PaperPlans.jsx','PaperPlanResults',{data:{items:[],note:'Prospective only'}},'No plans recorded for this date'],
  ['/src/PaperPlans.jsx','PaperPlanResults',{data:{items:[],error:'Recording paused'}},'Recording paused'],
  ['/src/NiftyPlan.jsx','default',{symbol:'SENSEX',research,usable:false},'SENSEX / OPTIONS READINESS'],
  ['/src/TradeBudget.jsx','default',{input:{options:{symbol:'SENSEX'}}},'Your SENSEX risk budget'],
  ['/src/TradeBudget.jsx','default',{input:{}},'verify today'],
  ['/src/NiftyPlan.jsx','default',{research,usable:false},'DATA BLOCKED'],
  ['/src/AlertPerformance.jsx','PerformanceResults',{data:{enabled:true,start:'2026-10-01',end:'2026-10-01',sent:1,with_acknowledgement_time:0,items:[],reliability:'Not established'}},'Reliability: Not established'],
  ['/src/AlertPerformance.jsx','PerformanceResults',{data:{enabled:false}},'Monitoring disabled.'],
  ['/src/IndicatorSignals.jsx','default',{usable:true,research:{indicator_signals:{'5':{status:'READY',events:[pattern]}}}},'PATTERN WATCH / STRETCH'],
  ['/src/IndicatorSignals.jsx','default',{usable:false,research:{indicator_signals:{'5':{status:'READY',events:[pattern]}}}},'Fresh, complete inputs'],
  ['/src/ChartEventDetails.jsx','default',{events:[pattern],selected:'p'},'PATTERN WATCH / STRETCH'],
  ['/src/OptionWatch.jsx','default',{watch:{status:'UNAVAILABLE',signal:'WAIT',observations:{status:'UNAVAILABLE',reason:'Fresh same-session snapshots about five minutes apart are required.'}}},'Fresh same-session snapshots'],
  ['/src/OptionWatch.jsx','default',{watch:{status:'UNAVAILABLE',signal:'WAIT',observations:{status:'READY',from:'2026-09-30T04:00:00Z',to:'2026-09-30T04:05:00Z',seconds:300,expiry:'2026-10-06',contracts:[{strike:25000,side:'CE',oi_change:0,oi_pct:null,ltp_change:1,iv_change:-0.2}]}}},'IV change -0.20 percentage points'],
  ['/src/StrikeGuide.jsx','default',{options,usable:false},'Live interpretation paused'],
  ['/src/OptionsGreeksGex.jsx','default',{symbol:'NIFTY',expiry:'2026-09-22'},'Greeks and gamma exposure'],
  ['/src/OptionsGreeksGex.jsx','default',{symbol:'NIFTY',expiry:'2026-09-22'},'Enter the OI multiplier'],
  ['/src/OptionsGreeksGex.jsx','default',{symbol:'NIFTY',expiry:'2026-09-22'},'Understand GEX in the Indian market'],
  ['/src/ExpiryPinNote.jsx','default',{options:{symbol:'NIFTY',expiry:'2026-11-10',spot:25970,rows:[{strike:25950,ce_oi:1,pe_oi:1},{strike:26000,ce_oi:9,pe_oi:8}]},now:new Date('2026-11-10T04:30:00Z')},'Expiry day: extra care for option buyers'],
  ['/src/ExpiryPinNote.jsx','default',{options:{symbol:'NIFTY',expiry:'2026-11-10',spot:25970,rows:[{strike:25950,ce_oi:1,pe_oi:1},{strike:26000,ce_oi:9,pe_oi:8}]},now:new Date('2026-11-10T04:30:00Z')},'30 points below'],
  ['/src/OptionsGreeksGex.jsx','default',{symbol:'NIFTY',expiry:'2026-09-22'},'India default: sellers short calls and puts'],
  ['/src/MarketAssessment.jsx','default',{usable:false},'Broader market view paused'],
  ['/src/MarketAssessment.jsx','RecordedAssessment',{view:{status:'READY',direction:'UP',phase:'EARLY WATCH',bullish_score:50,bearish_score:20,coverage:70,confidence:'LOW',supporting:['<unsafe>'],opposing:[],missing:[]}},'Historical assessment, not the current market view.'],
  ['/src/PaperTrading.jsx','PaperReport',{report:paper},'SYNTHETIC TEST DATA'],
  ['/src/PaperTrading.jsx','PaperReport',{report:paper},'How to interpret these results'],
  ['/src/PaperTrading.jsx','PaperReport',{report:missingBaseline},'Daily P&amp;L unavailable'],
  ['/src/PaperTrading.jsx','default',{},'No recorded-market replay has been validated yet.'],
  ['/src/CandleInspector.jsx','default',{bar:null,frame:'5'},'No completed candle available'],
  ['/src/CandleInspector.jsx','default',{bar:{time:1758510000,open:23400,high:23420,low:23390,close:23410},selected:true,frame:'5'},'Selected candle'],

  ['/src/OIDistribution.jsx','default',{options,usable:false},'Live interpretation paused'],
  ['/src/OIDistribution.jsx','default',{options,usable:false},'Unavailable'],
  ['/src/TechnicalDetails.jsx','default',{research,usable:false},'Live interpretation paused'],
  ['/src/TechnicalDetails.jsx','default',{research,usable:false},'Completed daily history unavailable'],
  ['/src/AlertGuide.jsx','default',{},'WAIT is not a decision to hold an existing position'],
  ['/src/AlertGuide.jsx','default',{},'telegram-alert-guide'],
  ['/src/Learn.jsx','default',{},'Fair Value Gap (FVG)'],
  ['/src/PriceChange.jsx','default',{change:42.51,percent:0.06},'+42.51 pts'],
  ['/src/PriceChange.jsx','default',{change:-42.51,percent:-0.06},'-0.06%'],
  ['/src/PriceChange.jsx','default',{change:0,percent:0},'0.00 pts'],
  ['/src/PriceChange.jsx','default',{change:null,percent:null},'Change unavailable'],
  ['/src/OptionLiquidity.jsx','default',{options,usable:false},'Current liquidity assessment paused'],
  ['/src/IntelligenceSources.jsx','default',{},'not an imported calendar'],
  ['/src/LiquidityZones.jsx','default',{research,options,usable:false},'Open Options for bid/ask spreads'],
  ['/src/MarketContext.jsx','MarketContextResults',{context:{enabled:true,status:'eod',data:{as_of:'2026-11-03',fetched_at:'2026-11-04T03:15:00Z',stock_breadth:{up:0,down:10},movers:{gainers:[{name:'<unsafe>',percent:0}]}}}},'0 up / 10 down / Unavailable unchanged'],
  ['/src/MarketContext.jsx','MarketContextResults',{context:{enabled:true,status:'cached_unavailable',data:{as_of:'2026-11-03'}}},'Cached / refresh unavailable'],
  ['/src/MarketContext.jsx','MarketContextResults',{context:{enabled:true}},'Missing data does not mean a neutral market'],
  ['/src/MarketContext.jsx','MarketContextResults',{context:{enabled:true,data:{as_of:'2026-11-03',movers:{gainers:[{name:'<unsafe>',percent:0}]}}}},'&lt;unsafe&gt; 0.00%'],
  ['/src/NewsGuide.jsx','default',{onChoose:()=>{}},'How to use news'],
  ['/src/NewsGuide.jsx','default',{onChoose:()=>{}},'Company or keyword searches headline titles only.'],
  ['/src/NewsGuide.jsx','default',{onChoose:()=>{}},'not a probability, price target or expected return.'],
  ['/src/NewsGuide.jsx','default',{onChoose:()=>{}},'Your page filters do not change its delivery rules.'],
  ['/src/MarketPulse.jsx','default',{},'Telegram status is unavailable until the server responds.'],
  ['/src/MarketPulse.jsx','default',{},'News &amp; events'],
  ['/src/Overview.jsx','default',{symbol:'NIFTY',onSelect:()=>{},now:Date.now()},'INDIA VIX'],
  ['/src/SetupWatch.jsx','default',{symbol:'NIFTY',usable:false,setups:[]},'Live setups paused'],
  ['/src/SetupWatch.jsx','default',{symbol:'SENSEX',usable:true,setups:[{id:'high',level_name:'Previous-day high',title:'Previous-day breakout',state:'CONFIRMED',direction:'UP',trigger:100,invalidation:99,next_level:null,evidence:['Two closes'],concerns:['No volume'],observed_at:'2026-09-18T05:00:00Z'}]},'CONFIRMED'],
  ['/src/Research.jsx','Research',{research,symbol:'NIFTY',usable:false,guided:true},'Live scenarios withheld'],
  ['/src/LiquidityZones.jsx','default',{symbol:'BANKNIFTY',usable:false,research:{...research,chart_bars:{'5':[{close:56100}]},zones:[{kind:'DEMAND CANDIDATE',low:56073.55,high:56083.38,confirmed_at:'2026-09-18T06:00:00Z',basis:'Confirmed price pivot; not observed resting orders'}]}},'56,073.55'],
  ['/src/MarketNow.jsx','default',{research,usable:false},'Live view paused'],
  ['/src/MarketNow.jsx','Freshness',{quality:null,now:Date.now()},'Unverified'],
  ['/src/Options.jsx','default',{options,research,guided:true},'Nearest ATM'],
  ['/src/Learn.jsx','default',{},'Trading terms, in plain language'],
  ['/src/Notifications.jsx','default',{},'Test sound'],
  ['/src/Research.jsx','History',{symbol:'NIFTY'},'Recent sessions']
 ];
 const setup={id:'low',level_name:'Opening-range low',state:'CANDIDATE',direction:'DOWN',trigger:23423.3,invalidation:23425.7,next_level:null,evidence:[],concerns:[],observed_at:'2026-09-22T05:10:00Z'};
 cases.push(
  ['/src/SetupWatch.jsx','default',{symbol:'NIFTY',usable:true,setups:[{...setup,state:'CONFIRMED',retest:{status:'HELD',as_of:'2026-09-22T05:15:00Z',note:'Later completed candle; not a prediction.'}}]},'Retest: HELD'],
  ['/src/SetupWatch.jsx','default',{symbol:'NIFTY',usable:true,setups:[{...setup,state:'INVALIDATED',retest:{status:'FAILED',as_of:'2026-09-22T05:20:00Z',note:'Closed back through the reference.'}}]},'Retest: FAILED'],
  ['/src/OptionExplorer.jsx','default',{options,usable:false},'Explore an expiry'],
  ['/src/OptionExplorer.jsx','ExpiryComparison',{baseline:options,selected:{...options,expiry:'2026-09-29',rows:[{strike:25100}]},usable:true,now:Date.now()},'No nearby strike is substituted'],
  ['/src/OptionExplorer.jsx','ExpiryComparison',{baseline:options,selected:{...options,expiry:'2026-09-29'},usable:false,now:Date.now()},'Historical comparison'],
  ['/src/OptionRisk.jsx','LotResults',{result:{ok:true,lots:2,size:75,quantity:150,premium:15150,cost:450,maxLoss:15600,expiryPnl:14400,greekPnl:null}},'15,600.00'],
  ['/src/OptionRisk.jsx','LotResults',{result:{ok:false,reason:'Lot size does not have a verified contract match.'}},'verified contract match'],
  ['/src/OptionRisk.jsx','default',{options,usable:false},'Current scenarios paused'],
  ['/src/OptionRisk.jsx','default',{options:{...options,rows:[]},usable:false},'No comparable contracts available'],
  ['/src/OptionRisk.jsx','default',{options,usable:false},'not per lot'],
  ['/src/OptionRisk.jsx','ScenarioResults',{expiry:{ok:true,intrinsic:200,pnl:97,maxLoss:103,breakeven:10103},greek:{ok:false,reason:'Greek estimates withheld'}},'10,103.00'],
  ['/src/OptionRisk.jsx','ScenarioResults',{expiry:{ok:false,reason:'Current scenarios paused'},greek:{ok:true,entry:101,mark:100,exit:99,pnl:-2,effects:{direction:0,curvature:0,time:0,volatility:0}}},'₹-2.00'],
  ['/src/SetupWatch.jsx','default',{symbol:'NIFTY',usable:true,setups:[setup]},'Bearish breakdown'],
  ['/src/SetupWatch.jsx','default',{symbol:'NIFTY',usable:true,setups:[{...setup,state:'INVALIDATED'}]},'Bearish setup invalidated'],
  ['/src/SetupWatch.jsx','default',{symbol:'NIFTY',usable:true,setups:[setup]},'23,425.70'],
  ['/src/Overview.jsx','default',{symbol:'NIFTY',now:Date.now(),onSelect:()=>{},dashboard:{market:{symbol:'NIFTY',spot:23423.3},quality:{status:'stale'}}},'23,423.30'],
  ['/src/Research.jsx','Research',{research,symbol:'NIFTY',usable:false,guided:true},'Overlay price labels and marker text']
 );
 const {initialNavigation}=await server.ssrLoadModule('/src/deskNavigation.mjs');
 assert.deepEqual(initialNavigation('?symbol=SENSEX&view=options'),{symbol:'SENSEX',page:'options'});
 assert.deepEqual(initialNavigation('?symbol=BANKNIFTY&view=learn'),{symbol:'BANKNIFTY',page:'learn'});
 assert.deepEqual(initialNavigation('?symbol=evil&view=https://evil.example'),{symbol:'NIFTY',page:'overview'});
 const {explorerSnapshot}=await server.ssrLoadModule('/src/OptionExplorer.jsx');
 const {niftyPlan}=await server.ssrLoadModule('/src/NiftyPlan.jsx');
 const planNow=Date.parse('2026-10-06T10:00:00+05:30');
 const planTime=new Date(planNow).toISOString();
 const planResearch={market_view:{status:'READY',as_of:planTime,option_watch:{side:'CE',signal:'CE WATCH',received_at:planTime}},frames:[{minutes:15,as_of:planTime,history_complete:true,direction:'UPTREND'}],setups:[{state:'CONFIRMED',direction:'UP',trigger:25000,invalidation:24950,observed_at:planTime}]};
 assert.equal(niftyPlan(planResearch,true,planNow).label,'CE WATCH');
 assert.equal(niftyPlan(planResearch,false,planNow).label,'WAIT');
 assert.equal(niftyPlan(planResearch,true,planNow+91000).label,'WAIT');
 assert.equal(niftyPlan(planResearch,true,planNow+16000).label,'WAIT');
 assert.equal(niftyPlan({...planResearch,setups:[]},true,planNow).label,'WAIT');
 assert.equal(niftyPlan({...planResearch,frames:[]},true,planNow).label,'WAIT');
 const putResearch=structuredClone(planResearch);putResearch.market_view.option_watch={side:'PE',signal:'PE WATCH',received_at:planTime};putResearch.frames[0].direction='DOWNTREND';putResearch.setups[0].direction='DOWN';
 assert.equal(niftyPlan(putResearch,true,planNow).label,'PE WATCH');
 const {default:SetupWatch}=await server.ssrLoadModule('/src/SetupWatch.jsx');
 const paused=renderToStaticMarkup(React.createElement(SetupWatch,{symbol:'NIFTY',usable:false,setups:[{...setup,retest:{status:'HELD'}}]}));
 assert.ok(!paused.includes('Retest: HELD'),'Stale setup must not show a held retest');
 const explorerData={options};
 assert.equal(explorerSnapshot(explorerData,'BANKNIFTY',options.expiry),null);
 assert.equal(explorerSnapshot(explorerData,options.symbol,'2026-09-29'),null);
 assert.equal(explorerSnapshot(explorerData,options.symbol,options.expiry),explorerData);
 for(const [file,name,props,expected] of cases){
  const module=await server.ssrLoadModule(file);
  const output=renderToStaticMarkup(React.createElement(module[name],props));
  assert.ok(output.includes(expected),file);
  assert.ok(!output.includes('NaN'),file);
  console.log('SSR render passed:',file,name);
 }
 console.log(`SSR cases passed: ${cases.length}`);
}finally{await server.close();}
