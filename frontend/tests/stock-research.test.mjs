import test from 'node:test';
import assert from 'node:assert/strict';
import {istDay,paperConfig,stockBrief} from '../src/stockResearch.mjs';
import {initialNavigation} from '../src/deskNavigation.mjs';
test('paper inputs keep blanks unavailable and accept actual zero cost assumptions',()=>{
 const form={capital:'100000',risk_pct:'.25',daily_loss:'1000',position_pct:'10',fee_bps:'0',slippage_bps:'0',max_spread_pct:'.3',min_turnover:'0',max_positions:'2',session_date:'2026-11-05',session_confirmed:true,assumptions_accepted:true};
 assert.equal(paperConfig(form,'TCS,INFY').fee_bps,0);assert.deepEqual(paperConfig(form,'TCS,INFY').symbols,['TCS','INFY']);
 assert.throws(()=>paperConfig({...form,capital:''},'TCS'),/Blank values/);assert.throws(()=>paperConfig({...form,risk_pct:'NaN'},'TCS'));
});
test('IST session day crosses UTC midnight correctly',()=>{assert.equal(istDay(new Date('2026-11-04T20:00:00Z')),'2026-11-05');});
test('stock dossier never invents valuation and retains observation identity',()=>{
 const row={symbol:'TEST',identity:{security_id:'1'},score:100,source_hash:'sha'};const report=stockBrief(row);
 assert.equal(report.data,row);assert.equal(report.valuation.status,'UNAVAILABLE');assert.equal(report.questions.length,4);assert.match(report.note,/not a win probability/);
 assert.equal(initialNavigation('?view=stocks&symbol=SENSEX').page,'stocks');
 assert.equal(initialNavigation('?view=server-paper').page,'server-paper');
});
