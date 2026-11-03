import test from 'node:test';
import assert from 'node:assert/strict';
import {tradeBudget} from '../src/tradeBudget.mjs';

function fixture(){
 const now=Date.parse('2026-10-06T10:00:00+05:30');
 const row={strike:25000,ce_security_id:'123',ce_bid:99,ce_ask:100,ce_bid_quantity:1000,ce_ask_quantity:1000,ce_lot_size:50};
 return {now,row,options:{symbol:'NIFTY',spot:25000,expiry:'2026-10-13',received_at:new Date(now).toISOString(),rows:[row]},side:'ce',usable:true,metadataAt:new Date(now).toISOString(),mode:'intraday',lossUsed:0,reservedRisk:0,availableCapital:100000,cost:2,stop:80};
}
test('budget deducts losses, reserved risk and costs; floors whole lots',()=>{
 const x=fixture();let r=tradeBudget(x);
 assert.equal(r.lots,2);assert.equal(r.plannedLoss,2200);assert.equal(r.fullPremiumRisk,10200);
 r=tradeBudget({...x,lossUsed:3000});assert.equal(r.lots,1);assert.equal(r.budget,2000);
 assert.equal(tradeBudget({...x,lossUsed:3000,reservedRisk:1000}).ok,false);
 assert.equal(tradeBudget({...x,lossUsed:5000}).ok,false);
 assert.equal(tradeBudget({...x,availableCapital:5000}).ok,false);
});
test('unknown values, bad stops, stale inputs and unmatched lots withhold sizing',()=>{
 const x=fixture();
 for(const change of [{lossUsed:NaN},{reservedRisk:NaN},{cost:NaN},{lossUsed:-1},{stop:99},{stop:100},{usable:false},{metadataAt:null},{now:x.now+16000}])
  assert.equal(tradeBudget({...x,...change}).ok,false,JSON.stringify(change));
 x.row.ce_lot_size=null;assert.equal(tradeBudget(x).ok,false);
});
test('overnight uses full premium and requires later exit before expiry',()=>{
 const x={...fixture(),mode:'overnight',holdUntil:'2026-10-08T15:00:00+05:30'};
 assert.equal(tradeBudget(x).ok,false); // 5100 per lot exceeds 3000 even though stop risk fits
 x.row.ce_bid=39;x.row.ce_ask=40;
 const r=tradeBudget(x);assert.equal(r.lots,1);assert.equal(r.plannedLoss,2100);
 for(const holdUntil of [null,'2026-10-06T15:00:00+05:30','2026-10-14T15:00:00+05:30'])
  assert.equal(tradeBudget({...x,holdUntil}).ok,false);
});
test('no expiry-day or insufficient displayed ask quantity',()=>{
 const x=fixture();x.options.expiry='2026-10-06';assert.equal(tradeBudget(x).ok,false);
 x.options.expiry='2026-10-13';x.row.ce_ask_quantity=50;assert.equal(tradeBudget(x).ok,false);
});
test('SENSEX uses its matched lot size and the same remaining daily budget',()=>{
 const x=fixture();x.options.symbol='SENSEX';x.row.ce_lot_size=20;
 const r=tradeBudget({...x,lossUsed:3000});assert.equal(r.budget,2000);assert.equal(r.lots,4);assert.equal(r.quantity,80);assert.equal(r.plannedLoss,1760);
 x.options.source_at=new Date(x.now-60000).toISOString();assert.equal(tradeBudget(x).ok,false);
});
