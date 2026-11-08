import test from 'node:test';
import assert from 'node:assert/strict';
import {snapshot,sensexFiveBarReturn} from '../src/marketSnapshot.mjs';
const now=Date.parse('2026-11-09T04:00:00Z'),time=new Date(now).toISOString();
const base=()=>({provider:'dhan',research:{frames:[{minutes:5,history_complete:true,direction:'UPTREND',as_of:time,rsi14:70}],market_view:{status:'READY',direction:'UP',as_of:time},option_summary:{pcr:0,ce_oi_change:0,pe_oi_change:-5,atm_call_iv:12,atm_put_iv:null}}});
test('uses closed, fresh inputs and retains true zero values',()=>{
 const result=snapshot(base(),true,now,{state:{items:[{name:'INDIA VIX',level:15,source_at:time}]}},{rows:[{symbol:'NIFTY',change_pct:0,source_at:time}]});
 assert.equal(result.zone,'Overbought');assert.equal(result.direction,'UP');assert.equal(result.pcr,0);
 assert.equal(result.ceOi,0);assert.equal(result.peOi,-5);assert.equal(result.vix,15);assert.equal(result.daily.NIFTY,0);assert.equal(result.daily.SENSEX,null);
});
test('simulated daily values are never presented as live returns',()=>{
 const data=base();data.provider='mock';const rows={rows:[{symbol:'NIFTY',status:'mock',change_pct:1,source_at:time}]};
 assert.equal(snapshot(data,false,now,null,rows).daily.NIFTY,null);
});
test('stale, incomplete and future inputs do not produce current readings',()=>{
 const data=base();assert.equal(snapshot(data,false,now,null,null).rsi,null);
 data.research.frames[0].as_of=new Date(now-421000).toISOString();
 data.research.market_view.as_of=new Date(now+1000).toISOString();
 const result=snapshot(data,true,now,{state:{items:[{name:'INDIA VIX',level:15,source_at:new Date(now-61000).toISOString()}]}},{rows:[]});
 assert.equal(result.rsi,null);assert.equal(result.direction,null);assert.equal(result.vix,null);
});
test('RSI zones and invalid values are explicit',()=>{
 for(const [value,zone] of [[30,'Oversold'],[31,'Between 30 and 70'],[101,'Unavailable']]){
  const data=base();data.research.frames[0].rsi14=value;assert.equal(snapshot(data,true,now,null,null).zone,zone);
 }
});
test('price zone needs a confirmed matching range and fresh data',()=>{
 const data=base();data.market={spot:100};data.research.zones=[{kind:'DEMAND CANDIDATE',low:99,high:101,confirmed_at:time}];
 assert.equal(snapshot(data,true,now,null,null).priceZone,'DEMAND CANDIDATE');
 assert.equal(snapshot(data,false,now,null,null).priceZone,null);
 data.research.zones[0].confirmed_at=new Date(now+1000).toISOString();
 assert.equal(snapshot(data,true,now,null,null).priceZone,null);
});
test('SENSEX return uses six dated completed observations and refuses mock or insufficient history',()=>{
 const h={symbol:'SENSEX',provider:'dhan',days:['02','03','04','05','06','07'].map((d,i)=>({date:`2026-11-${d}`,price:{close:100+i}}))};
 assert.equal(sensexFiveBarReturn(h,now).percent,5.000000000000004);
 assert.equal(sensexFiveBarReturn({...h,provider:'mock'},now),null);
 assert.equal(sensexFiveBarReturn({...h,days:h.days.slice(1)},now),null);
 assert.equal(sensexFiveBarReturn(h,NaN),null);
 const impossible=structuredClone(h);impossible.days[0].date='2026-02-30';
 assert.equal(sensexFiveBarReturn(impossible,now),null);
 const duplicate=structuredClone(h);duplicate.days[4].date=duplicate.days[3].date;
 assert.equal(sensexFiveBarReturn(duplicate,now),null);
 h.days[5].date='2026-11-09';assert.equal(sensexFiveBarReturn(h,now),null);
});
