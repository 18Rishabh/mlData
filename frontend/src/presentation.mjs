export const formatNumber = (value, digits=2) => value == null ? '\u2014' : value.toLocaleString('en-IN',{maximumFractionDigits:digits});
export function freshness(value,now,limit){
 const age=value?(now-Date.parse(value))/1000:NaN;
 if(!Number.isFinite(age)||age< -5)return {fresh:false,text:'Unverified'};
 const seconds=Math.max(0,Math.floor(age));
 return {fresh:age<=limit,text:`${seconds<60?seconds+'s':Math.floor(seconds/60)+'m'} ago${age>limit?' / stale':''}`};
}
export function marketBrief(research,usable){
 const frame=research?.frames?.find(f=>f.minutes===5),higher=research?.frames?.find(f=>f.minutes===15);
 const view=trendMeaning(frame,usable);
 const valid=f=>f?.history_complete&&['UPTREND','DOWNTREND','MIXED'].includes(f.direction);
 if(!usable||!valid(frame))return {...view,evidence:'Fresh, complete inputs are required for a current interpretation.',concern:'Recorded values provide historical context only.',next:'Wait for verified data and enough completed candles.'};
 const setup=[...(research?.setups||[])].sort((a,b)=>['CANDIDATE','CONFIRMED','WATCHING','INVALIDATED'].indexOf(a.state)-['CANDIDATE','CONFIRMED','WATCHING','INVALIDATED'].indexOf(b.state))[0];
 return {...view,evidence:`5-minute trend: ${view.title.toLowerCase()}. ${valid(higher)?'15-minute trend: '+trendMeaning(higher,true).title.toLowerCase()+'.':'15-minute evidence is incomplete.'}`,
 concern:!valid(higher)?'Higher-timeframe confirmation is unavailable.':higher.direction!==frame.direction?'The 5-minute and 15-minute views disagree.':'Aligned timeframes describe price behavior, not independent proof of continuation.',
 next:setup?`${setup.level_name}: buffered trigger ${formatPrice(setup.trigger)}. ${setup.state==='CANDIDATE'?'Watch for a second consecutive completed 5-minute close beyond the trigger.':setup.state==='CONFIRMED'?setup.invalidation_rule:'Wait for the two-close confirmation sequence.'}`:'Watch previous-day and opening-range levels as they become available.'};
}
export function describeChanges(previous,current){
 if(!previous)return [];
 if(previous.usable!==current.usable)return [current.usable?'Fresh inputs restored; comparison baseline restarted.':'Live analysis paused: inputs are stale, incomplete or disconnected.'];
 if(!current.usable)return [];
 const changes=[];
 for(const frame of current.research.frames||[]){
  const old=previous.research.frames?.find(f=>f.minutes===frame.minutes);
  if(old&&old.direction!==frame.direction)changes.push(`${frame.minutes}-minute trend: ${old.direction} → ${frame.direction}.`);
 }
 for(const setup of current.research.setups||[]){
  const old=previous.research.setups?.find(s=>s.id===setup.id);
  if(old&&old.state!==setup.state)changes.push(`${setup.level_name}: ${old.state} → ${setup.state}.`);
 }
 return changes;
}
export function regularHours(now=Date.now()){
 const parts=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',weekday:'short',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(now));
 const get=type=>parts.find(p=>p.type===type)?.value;
 const minute=Number(get('hour'))*60+Number(get('minute'));
 return !['Sat','Sun'].includes(get('weekday'))&&minute>=555&&minute<=930;
}
export function trendMeaning(frame,usable){
 if(!usable)return {title:'Live view paused',text:'Read the last snapshot for context. Fresh, complete data is needed before evaluating a new setup.',tone:'neutral'};
 if(!frame||!frame.history_complete||['STALE','WARMING UP','INCOMPLETE HISTORY'].includes(frame.direction))return {title:'More data needed',text:'This timeframe is still warming up or has missing candles. No directional conclusion yet.',tone:'neutral'};
 if(frame.direction==='UPTREND')return {title:'Price leaning upward',text:'Price is above the fast average, which is above the slow average. This describes the trend; it does not guarantee another rise.',tone:'up'};
 if(frame.direction==='DOWNTREND')return {title:'Price leaning downward',text:'Price is below the fast average, which is below the slow average. Watch for a break of structure before assuming continuation.',tone:'down'};
 return {title:'No clear alignment',text:'Price and the moving averages are not aligned. Mixed signals can make breakouts less convincing.',tone:'neutral'};
}
export const alertHelp={
 'LEVEL WATCH':{title:'DEMA / support and resistance changed',why:'A closed candle crossed, rejected or returned through a watched price reference.',check:'Review the numeric levels and whether the next close holds. A wick test alone does not confirm a reversal.'},
 'CANDLE WATCH':{title:'Candle watch / later range break',why:'A completed candle pattern received later price follow-through on 15 minutes.',check:'Compare the broader trend and watch the original pattern range. This is not a guaranteed reversal.'},
 'PATTERN WATCH':{title:'Indicator pattern watch',why:'A named combination appeared on a completed candle. Purple distinguishes it from ordinary trend alerts.',check:'Read the stage, evidence, next check and invalidation. A stretch or recovery does not establish a trend reversal.'},
 'MARKET VIEW':{title:'Broader market view changed',why:'The phase, direction or evidence confidence changed on a completed 1-minute candle.',check:'Review the supporting and conflicting evidence. An early watch is unconfirmed; scores are not probabilities.'},
 'SETUP CONFIRMED':{title:'Setup confirmed by closed candles',why:'Two consecutive closes held beyond the buffered level.',check:'Read the invalidation and conflicting evidence. Confirmation is not a success probability.'},
 'SETUP INVALIDATED':{title:'Setup returned through its level',why:'A breakout candidate or confirmed setup closed back inside.',check:'Reassess continuation; a failed breakout does not automatically confirm a reversal.'},
 'AUTHENTICATION':{title:'Broker authentication needs attention',why:'Fresh data and market monitoring depend on a working broker token.',check:'Read authentication status. If expired, replace the token and restart the backend.'},
 'FOLLOW-THROUGH':{title:'Breakout held for two candles',why:'The move has more confirmation than a single candle.',check:'Check the 15-minute trend and the level that would invalidate the move.'},
 'FAILED BREAKOUT':{title:'Price returned inside the level',why:'The earlier breakout has lost follow-through.',check:'Reassess any continuation idea. Watch whether price can reclaim the level.'},
 'STRONG TREND CHANGE':{title:'Trend direction changed',why:'Moving-average alignment changed while measured trend strength was elevated.',check:'Compare with the higher timeframe and nearby support or resistance.'},
 'LARGE CLOSED CANDLE':{title:'An unusually large move',why:'The last completed candle was large relative to recent volatility.',check:'Expect wider price swings. A large candle alone does not identify a good entry.'}
};
export function selectOptionRows(options,all=false){
 if(!options?.rows?.length)return {rows:[],atm:null};
 const index=options.rows.reduce((best,row,i,rows)=>Math.abs(row.strike-options.spot)<Math.abs(rows[best].strike-options.spot)?i:best,0);
 return {atm:options.rows[index].strike,rows:all?options.rows:options.rows.slice(Math.max(0,index-5),index+6)};
}

export const formatPrice = value => Number.isFinite(value) ? value.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2}) : '\u2014';
export function formatTimestamp(value){
 const date=value==null?null:new Date(value);
 return !date||!Number.isFinite(date.getTime())?'Unverified':date.toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false})+' IST';
}
// Selected quote, movement and source time must all come from the displayed dashboard.
export function selectedQuote(row,symbol,dashboard){
 if(row.symbol!==symbol)return row;
 if(dashboard?.market?.symbol!==symbol)return {symbol,spot:null,change:null,change_pct:null,source_at:null,status:'connecting'};
 return {symbol,spot:dashboard.market.spot,change:dashboard.market.change,change_pct:dashboard.market.change_pct,source_at:dashboard.quality?.quote_source_at,status:dashboard.quality?.status};
}
export function setupHeading(setup){
 const direction=setup.direction==='UP'?'Bullish':setup.direction==='DOWN'?'Bearish':'Directional';
 return `${direction} ${setup.state==='INVALIDATED'?'setup invalidated':setup.direction==='DOWN'?'breakdown':'breakout'}`;
}
