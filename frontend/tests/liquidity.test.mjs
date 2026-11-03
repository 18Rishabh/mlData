import test from 'node:test';
import assert from 'node:assert/strict';
import {optionLiquidity} from '../src/optionLiquidity.mjs';
test('spread uses valid two-sided midpoint and preserves locked state',()=>{
 const q=optionLiquidity({ce_bid:99,ce_ask:101},'ce');
 assert.equal(q.spread,2);assert.equal(q.percent,2);
 assert.equal(optionLiquidity({ce_bid:100,ce_ask:100},'ce').status,'Locked quote');
});
test('missing zero nonfinite and crossed quotes never become good spreads',()=>{
 for(const row of [{},{ce_bid:0,ce_ask:100},{ce_bid:100,ce_ask:null},{ce_bid:NaN,ce_ask:100},{ce_bid:102,ce_ask:100}]){
  assert.equal(optionLiquidity(row,'ce').spread,null);
  assert.equal(optionLiquidity(row,'ce').percent,null);
 }
});
