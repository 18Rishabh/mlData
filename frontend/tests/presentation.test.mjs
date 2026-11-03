import test from 'node:test';
import assert from 'node:assert/strict';
import {trendMeaning,selectOptionRows,regularHours,formatNumber} from '../src/presentation.mjs';
test('stale inputs suppress directional guidance even if the recorded trend is up',()=>{
 assert.equal(trendMeaning({direction:'UPTREND',history_complete:true},false).title,'Live view paused');
 assert.equal(trendMeaning({direction:'UPTREND',history_complete:false},true).title,'More data needed');
 assert.equal(trendMeaning({direction:'STALE',history_complete:true},true).title,'More data needed');
});
test('valid trend and mixed conditions are distinguished',()=>{
 assert.equal(trendMeaning({direction:'UPTREND',history_complete:true},true).tone,'up');
 assert.equal(trendMeaning({direction:'DOWNTREND',history_complete:true},true).tone,'down');
 assert.equal(trendMeaning({direction:'MIXED',history_complete:true},true).tone,'neutral');
 assert.equal(trendMeaning(null,true).title,'More data needed');
});
test('nearest ATM stays visible at either edge and missing data is not a zero',()=>{
 const options={spot:109.8,rows:Array.from({length:21},(_,i)=>({strike:100+i}))};
 assert.equal(selectOptionRows(options).atm,110);
 assert.equal(selectOptionRows(options).rows.length,11);
 assert.equal(selectOptionRows({...options,spot:150}).rows.at(-1).strike,120);
 assert.equal(selectOptionRows({...options,spot:50}).rows[0].strike,100);
 assert.equal(selectOptionRows(options,true).rows.length,21);
 assert.deepEqual(selectOptionRows({rows:[]}),{rows:[],atm:null});
 assert.equal(formatNumber(null),'\u2014');
 assert.equal(formatNumber(0),'0');
});
test('regular-hours hint uses India time and excludes weekends without claiming a holiday calendar',()=>{
 assert.equal(regularHours(Date.parse('2026-09-18T04:00:00Z')),true);
 assert.equal(regularHours(Date.parse('2026-09-19T04:00:00Z')),false);
 assert.equal(regularHours(Date.parse('2026-09-18T01:00:00Z')),false);
 assert.equal(regularHours(Date.parse('2026-09-18T12:00:00Z')),false);
});

import {marketBrief,describeChanges,freshness} from '../src/presentation.mjs';
test('summary withholds stale setups and explains timeframe conflicts',()=>{
 const research={frames:[{minutes:5,direction:'UPTREND',history_complete:true},{minutes:15,direction:'DOWNTREND',history_complete:true}],setups:[]};
 assert.equal(marketBrief(research,false).title,'Live view paused');
 assert.match(marketBrief(research,true).concern,/disagree/);
 assert.equal(freshness(null,Date.now(),15).text,'Unverified');
 assert.equal(freshness('2026-09-18T04:00:00Z',Date.parse('2026-09-18T04:00:20Z'),15).fresh,false);
});
test('change feed baselines initial snapshots and recovery, suppressing stale transitions',()=>{
 const old={usable:true,research:{frames:[{minutes:5,direction:'UPTREND'}],setups:[]}};
 const next={usable:true,research:{frames:[{minutes:5,direction:'DOWNTREND'}],setups:[]}};
 assert.deepEqual(describeChanges(null,next),[]);
 assert.equal(describeChanges(old,next).length,1);
 assert.deepEqual(describeChanges({...old,usable:false},{...next,usable:false}),[]);
 assert.match(describeChanges({...old,usable:false},next)[0],/baseline restarted/);
});

import {formatPrice,formatTimestamp,selectedQuote,setupHeading} from '../src/presentation.mjs';
test('prices retain two decimals and timestamps use explicit IST with missing values unknown',()=>{
 assert.equal(formatPrice(23425.7),'23,425.70');
 assert.equal(formatPrice(0),'0.00');
 for(const value of [null,undefined,NaN,Infinity])assert.equal(formatPrice(value),'\u2014');
 assert.match(formatTimestamp('2026-09-22T05:10:00Z'),/10:40:00 IST$/);
 assert.equal(formatTimestamp('bad'),'Unverified');
 assert.equal(formatTimestamp(null),'Unverified');
});
test('selected ticker uses complete main snapshot even when overview is newer or main quote missing',()=>{
 const row={symbol:'NIFTY',spot:101,change:2,change_pct:2,source_at:'newer',status:'ready'};
 const dashboard={market:{symbol:'NIFTY',spot:100,change:1,change_pct:1},quality:{quote_source_at:'older',status:'stale'}};
 assert.deepEqual(selectedQuote(row,'NIFTY',dashboard),{symbol:'NIFTY',spot:100,change:1,change_pct:1,source_at:'older',status:'stale'});
 assert.equal(selectedQuote(row,'BANKNIFTY',dashboard),row);
 assert.equal(selectedQuote(row,'NIFTY',null).spot,null);
 assert.equal(selectedQuote(row,'NIFTY',{market:{symbol:'BANKNIFTY',spot:200}}).spot,null);
 assert.equal(selectedQuote(row,'NIFTY',{...dashboard,market:{symbol:'NIFTY',spot:null}}).spot,null);
});
test('directional setup names distinguish breakdown and invalidation without reversing direction',()=>{
 assert.equal(setupHeading({direction:'UP',state:'CONFIRMED'}),'Bullish breakout');
 assert.equal(setupHeading({direction:'DOWN',state:'CANDIDATE'}),'Bearish breakdown');
 assert.equal(setupHeading({direction:'UP',state:'INVALIDATED'}),'Bullish setup invalidated');
});
