import test from 'node:test';
import assert from 'node:assert/strict';
import {dashboardUsable} from '../src/dashboardReadiness.mjs';

const now=Date.parse('2026-11-09T04:00:00Z');
const valid=()=>({provider:'dhan',market:{symbol:'NIFTY'},quality:{usable_for_analysis:true,
 quote_source_at:new Date(now).toISOString(),chain_received_at:new Date(now).toISOString()}});
test('accepts only fresh supported data for the selected index',()=>{
 const data=valid(); assert.equal(dashboardUsable(data,'NIFTY',now,''),true);
 assert.equal(dashboardUsable({...data,provider:'upstox'},'NIFTY',now,''),true);
 for(const provider of ['mock',undefined,'unknown']) assert.equal(dashboardUsable({...data,provider},'NIFTY',now,''),false);
 assert.equal(dashboardUsable(data,'SENSEX',now,''),false);
 assert.equal(dashboardUsable(data,'NIFTY',now,'disconnected'),false);
 assert.equal(dashboardUsable(data,'NIFTY',NaN,''),false);
});
test('fails closed for missing, malformed, stale and future inputs',()=>{
 for(const field of ['quote_source_at','chain_received_at']) for(const value of [null,'','invalid',new Date(now-15001).toISOString(),new Date(now+5001).toISOString()]) {
  const data=valid(); data.quality[field]=value;
  assert.equal(dashboardUsable(data,'NIFTY',now,''),false,`${field}: ${value}`);
 }
 for(const value of [null,undefined,0,'false','true',false]) {
  const data=valid(); data.quality.usable_for_analysis=value;
  assert.equal(dashboardUsable(data,'NIFTY',now,''),false);
 }
 assert.equal(dashboardUsable({provider:'dhan'},'NIFTY',now,''),false);
});
test('freshness bounds are inclusive',()=>{
 const data=valid(); data.quality.quote_source_at=new Date(now-15000).toISOString();
 data.quality.chain_received_at=new Date(now+5000).toISOString();
 assert.equal(dashboardUsable(data,'NIFTY',now,''),true);
});
