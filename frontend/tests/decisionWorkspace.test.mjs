import test from 'node:test';
import assert from 'node:assert/strict';
import {decisionWorkspace} from '../src/decisionWorkspace.mjs';
const now=Date.parse('2026-11-09T05:00:02Z');
const fixture=()=>({schema:'index-decision-v1',symbol:'NIFTY',decision_id:'abc',data_state:'AVAILABLE',
 evaluated_at:new Date(now).toISOString(),valid_until:new Date(now+15000).toISOString(),
 technical:{bullish_score:70,bearish_score:0,coverage:85,watch:'CE WATCH',watch_at:new Date(now).toISOString()}});
test('watch is research while action stays blocked for every index',()=>{
 for(const symbol of ['NIFTY','BANKNIFTY','SENSEX']){
  const value=decisionWorkspace({...fixture(),symbol,action:'BUY CE',eligible:true},symbol,true,now);
  assert.equal(value.watch,'CE WATCH');assert.equal(value.action,'WAIT');assert.equal(value.state,'DATA BLOCKED');
 }
});
test('old server, wrong index, stale response and unavailable inputs fail closed',()=>{
 for(const [d,s,u,t] of [[null,'NIFTY',true,now],[fixture(),'SENSEX',true,now],
  [fixture(),'NIFTY',false,now],[fixture(),'NIFTY',true,now+16000],[fixture(),'NIFTY',true,NaN]]){
  const value=decisionWorkspace(d,s,u,t);assert.equal(value.watch,'WAIT');assert.equal(value.scores,null);
 }
});
test('missing and inconsistent evidence never become zero or confidence',()=>{
 for(const value of [null,true,NaN,101,-1,'70']){
  const d=fixture();d.technical.bullish_score=value;
  assert.equal(decisionWorkspace(d,'NIFTY',true,now).scores,null);
 }
 const d=fixture();d.technical.coverage=60;assert.equal(decisionWorkspace(d,'NIFTY',true,now).scores,null);
});
test('watch expires independently and future clocks are rejected',()=>{
 const d=fixture();d.technical.watch_at=new Date(now-16000).toISOString();
 assert.equal(decisionWorkspace(d,'NIFTY',true,now).watch,'WAIT');
 d.evaluated_at=new Date(now+6000).toISOString();assert.equal(decisionWorkspace(d,'NIFTY',true,now).available,false);
});
