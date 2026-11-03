import test from 'node:test';
import assert from 'node:assert/strict';
import {optionChartUsable,matchingOptionChart} from '../src/optionChartState.mjs';
test('option chart ages without another network response and rejects future/incomplete data',()=>{
 const now=Date.parse('2026-09-23T04:30:00Z');const data={usable:true,research:{frames:[{minutes:5,as_of:new Date(now).toISOString(),history_complete:true,direction:'UPTREND'}]}};
 assert.equal(optionChartUsable(data,now),true);
 assert.equal(optionChartUsable(data,now+420001),false);
 assert.equal(optionChartUsable(data,now-1),false);
 data.research.frames[0].history_complete=false;
 assert.equal(optionChartUsable(data,now),false);
});
test('option response must match expiry strike side and underlying exactly',()=>{
 const data={symbol:'NIFTY',expiry:'2026-09-29',strike:25000,side:'ce'};
 assert.equal(matchingOptionChart(data,'NIFTY','2026-09-29','25000','ce'),true);
 for(const change of [{symbol:'BANKNIFTY'},{expiry:'2026-10-06'},{strike:25100},{side:'pe'}])assert.equal(matchingOptionChart({...data,...change},'NIFTY','2026-09-29','25000','ce'),false);
});
