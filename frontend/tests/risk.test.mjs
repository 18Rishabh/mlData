import test from 'node:test';
import assert from 'node:assert/strict';
import {compareContracts,expiryTime,riskBase,expiryScenario,greekScenario,numericInput,lotScenario} from '../src/optionRisk.mjs';

const now=Date.parse('2026-09-22T05:00:00Z');
function fixture(side='ce'){
 const row={strike:10000,ce_security_id:'123',pe_security_id:'124',ce_bid:99,ce_ask:101,pe_bid:99,pe_ask:101,ce_iv:15,pe_iv:15,ce_greeks:{delta:0.5,gamma:0.001,theta:-12,vega:8},pe_greeks:{delta:-0.5,gamma:0.001,theta:-12,vega:8}};
 return {row,options:{symbol:'NIFTY',spot:10000,expiry:'2026-09-29',received_at:new Date(now).toISOString(),rows:[row]},side,now,usable:true,cost:0,expirySpot:10200,movePct:0,hours:0,ivPoints:0};
}
test('expiry payoff: call, put, costs, break-even and loss are per unit',()=>{
 const call=expiryScenario({...fixture(),cost:2});
 assert.equal(call.pnl,97);assert.equal(call.maxLoss,103);assert.equal(call.breakeven,10103);
 const put=expiryScenario({...fixture('pe'),expirySpot:9800,cost:2});
 assert.equal(put.pnl,97);assert.equal(put.breakeven,9897);
 assert.equal(expiryScenario({...fixture(),expirySpot:9000}).pnl,-101);
 assert.equal(expiryScenario({...fixture(),expirySpot:10101}).pnl,0);
 assert.equal(expiryScenario({...fixture('pe'),expirySpot:0}).intrinsic,10000);
 assert.equal(expiryScenario({...fixture('pe'),cost:10000}).breakeven,null);
});
test('zero-move pre-expiry scenario loses full spread plus entered costs',()=>{
 const result=greekScenario({...fixture(),cost:3});
 assert.equal(result.mark,100);assert.equal(result.exit,99);assert.equal(result.pnl,-5);
});
test('Greek contributions use index points, calendar days and IV percentage points',()=>{
 const result=greekScenario({...fixture(),movePct:0.1,hours:12,ivPoints:1});
 assert.deepEqual(result.effects,{direction:5,curvature:0.05,time:-6,volatility:8});
 assert.ok(Math.abs(result.pnl-5.05)<1e-10);
 assert.equal(greekScenario({...fixture('pe'),movePct:0.1}).effects.direction,-5);
});
test('stale, future, incomplete and unknown receipt snapshots withhold both estimates',()=>{
 for(const change of [{usable:false},{now:now+16000},{now:now-6000}]){
  const input={...fixture(),...change};assert.equal(expiryScenario(input).ok,false);assert.equal(greekScenario(input).ok,false);
 }
 const input=fixture();input.options.received_at=null;assert.equal(riskBase(input).ok,false);
});
test('invalid quote or missing identity never substitutes last price',()=>{
 for(const change of [{ce_bid:null},{ce_ask:0},{ce_bid:102},{ce_security_id:null},{ce_security_id:'0'}]){
  const input=fixture();Object.assign(input.row,{ce_ltp:100},change);assert.equal(riskBase(input).ok,false);
 }
 const input=fixture();input.options.rows=[];assert.equal(riskBase(input).ok,false);
});
test('calendar expiry validation and near-expiry approximation guard',()=>{
 assert.ok(Number.isNaN(expiryTime('2026-02-30')));
 assert.ok(Number.isNaN(expiryTime('bad')));
 assert.equal(expiryTime('2026-09-22'),Date.parse('2026-09-22T10:00:00Z'));
 const input=fixture();input.options.expiry='2026-09-22';
 assert.equal(expiryScenario(input).ok,true);assert.equal(greekScenario(input).ok,false);
 input.options.expiry='2026-09-21';assert.equal(expiryScenario(input).ok,false);
});
test('missing Greeks, impossible IV or out-of-range scenarios are withheld',()=>{
 for(const change of [{movePct:1.1},{hours:-1},{hours:25},{ivPoints:2.1},{cost:-1},{cost:NaN}])assert.equal(greekScenario({...fixture(),...change}).ok,false);
 for(const change of [{delta:null},{delta:-0.1},{gamma:-1},{theta:undefined},{vega:NaN}]){
  const input=fixture();Object.assign(input.row.ce_greeks,change);assert.equal(greekScenario(input).ok,false);
 }
 const input=fixture();input.row.ce_iv=1;assert.equal(greekScenario({...input,ivPoints:-1}).ok,false);
 input.row.ce_iv=15;input.row.ce_greeks.theta=-10000;assert.equal(greekScenario({...input,hours:24}).ok,false);
});
test('expired contracts remain ineligible even if receipt is fresh',()=>{
 const input=fixture();input.now=expiryTime(input.options.expiry);input.options.received_at=new Date(input.now).toISOString();
 assert.equal(riskBase(input).ok,false);
});
test('comparison selects nearest five, keeps source unmodified and sorts missing spreads last',()=>{
 const options={spot:100,rows:Array.from({length:9},(_,i)=>({strike:96+i,ce_bid:i===4?null:10,ce_ask:11+i}))};
 const original=JSON.stringify(options);
 assert.deepEqual(compareContracts(options).map(r=>r.strike),[98,99,100,101,102]);
 assert.equal(compareContracts(options,'ce','spread').at(-1).strike,100);
 assert.equal(JSON.stringify(options),original);
 assert.deepEqual(compareContracts({...options,spot:null}),[]);
});
test('blank numeric fields are unavailable, explicit zero stays zero',()=>{
 for(const value of ['', ' ', undefined, 'x'])assert.ok(Number.isNaN(numericInput(value)));
 assert.equal(numericInput('0'),0);
 assert.equal(expiryScenario({...fixture(),expirySpot:NaN}).ok,false);
});

test('lot totals scale premium, costs and P&L without changing per-unit break-even',()=>{
 const input={...fixture(),metadataAt:new Date(now).toISOString(),lots:2,cost:3};input.row.ce_lot_size=75;
 const expiry=expiryScenario(input),greek=greekScenario(input);
 const result=lotScenario(input,expiry,greek);
 assert.equal(result.quantity,150);assert.equal(result.premium,15150);assert.equal(result.cost,450);
 assert.equal(result.maxLoss,15600);assert.equal(result.expiryPnl,14400);assert.equal(result.greekPnl,-750);
 assert.equal(expiry.breakeven,10104);
});
test('missing/mismatched or stale lot metadata and invalid lot counts withhold totals',()=>{
 const input={...fixture(),metadataAt:new Date(now).toISOString(),lots:1};input.row.ce_lot_size=75;
 for(const change of [{metadataAt:null},{metadataAt:new Date(now-3601000).toISOString()},{lots:0},{lots:1.5},{lots:101},{lots:NaN},{usable:false}]){
  assert.equal(lotScenario({...input,...change},expiryScenario(input),greekScenario(input)).ok,false);
 }
 for(const size of [null,0,-1,1.5,100001]){input.row.ce_lot_size=size;assert.equal(lotScenario(input,expiryScenario(input),greekScenario(input)).ok,false);}
});
test('lot metadata crosses neither IST date nor missing pre-expiry estimate',()=>{
 const input={...fixture(),metadataAt:new Date(now).toISOString(),lots:1};input.row.ce_lot_size=75;
 assert.equal(lotScenario(input,expiryScenario(input),{ok:false}).greekPnl,null);
 input.now=Date.parse('2026-09-22T18:31:00Z');input.options.received_at=new Date(input.now).toISOString();
 input.metadataAt='2026-09-22T18:29:00Z';
 assert.equal(lotScenario(input,expiryScenario(input),greekScenario(input)).ok,false);
});
test('overflowed lot totals are unavailable',()=>{
 const input={...fixture(),metadataAt:new Date(now).toISOString(),lots:100,cost:Number.MAX_VALUE};input.row.ce_lot_size=75;
 assert.equal(lotScenario(input,expiryScenario(input),greekScenario(input)).ok,false);
});
