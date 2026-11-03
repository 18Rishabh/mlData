import test from 'node:test';
import assert from 'node:assert/strict';
import {optionMeaning} from '../src/optionMeaning.mjs';
test('automatic chain explains four price/OI patterns without attributing writing',()=>{
 for(const [price,oi,pattern] of [[12,110,'long build-up'],[8,110,'short build-up'],[12,90,'short covering'],[8,90,'long unwinding']]){
  const m=optionMeaning({strike:100,ce_ltp:price,ce_previous_close:10,ce_oi:oi,ce_prev_oi:100},'ce',101,true);
  assert.match(m.pattern,new RegExp(pattern));assert.match(m.pattern,/heuristic/);assert.equal(m.moneyness,'In the money');
 }
});
test('missing and stale chain data withhold interpretation; real zero remains zero',()=>{
 assert.equal(optionMeaning({pe_ltp:0,pe_previous_close:10,pe_oi:0,pe_prev_oi:100,strike:100},'pe',101,true).oiChange,-100);
 assert.equal(optionMeaning({ce_ltp:10,ce_previous_close:null,ce_oi:2,ce_prev_oi:1},'ce',100,true).title,'Not enough evidence');
 assert.equal(optionMeaning({},'ce',100,false).title,'Live interpretation paused');
});
