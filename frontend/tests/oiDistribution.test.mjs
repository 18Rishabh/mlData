import {test} from 'node:test';
import assert from 'node:assert/strict';
import {oiDistribution} from '../src/oiDistribution.mjs';
test('preserves missing versus zero and uses a common full-chain scale',()=>{
 const options={spot:100,rows:[{strike:100,ce_oi:0,pe_oi:null,ce_oi_change:-5},{strike:110,ce_oi:50,pe_oi:100}]};
 const view=oiDistribution(options);
 assert.equal(view.rows[0].legs[0].width,0);
 assert.equal(view.rows[0].legs[1].value,null);
 assert.equal(view.rows[0].legs[0].change,-5);
 assert.equal(view.rows[1].legs[0].width,50);
 assert.equal(options.rows[0].strike,100);
});
test('nearby is bounded, absent spot is explicit, all allows browsing',()=>{
 const rows=Array.from({length:20},(_,i)=>({strike:100+i,ce_oi:i,pe_oi:-1}));
 assert.equal(oiDistribution({spot:110,rows}).rows.length,9);
 assert.equal(oiDistribution({rows}).rows.length,0);
 assert.equal(oiDistribution({rows},true).rows.length,20);
 assert.equal(oiDistribution({rows},true).rows[0].legs[1].value,null);
 assert.deepEqual(oiDistribution({rows:[]}).rows,[]);
});
