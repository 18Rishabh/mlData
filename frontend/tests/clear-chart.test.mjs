import test from 'node:test';
import assert from 'node:assert/strict';
import {candleAt,compactMarkers,nearestReferences,chartPreset,eventFamily,readChartPreferences} from '../src/clearChart.mjs';
test('candle inspector matches exact timestamps and frame; missing is distinct from zero',()=>{
 const time=12300,r={chart_bars:{'5':[{time:new Date(time*1000).toISOString(),close:100}]},chart_technicals:{'5':{rsi:[{time:time-300,value:70}],macd:[{time,value:0}],adx:[{time,value:NaN}]}},chart_emas:{'5':{'20':[{time,value:101}]}}};
 const bar=candleAt(r,'5',time);assert.equal(bar.macd,0);assert.equal(bar.rsi,null);assert.equal(bar.adx,null);assert.equal(bar.ema20,101);assert.equal(candleAt(r,'15',time),null);assert.equal(candleAt(r,'5',time+300),null);
});
test('nearest references choose one on each side and do not invent missing reference',()=>{
 const levels=[{price:90},{price:99},{price:101},{price:120},{price:null}];
 assert.deepEqual(nearestReferences(levels,100).map(x=>x.price),[99,101]);assert.deepEqual(nearestReferences(levels,80).map(x=>x.price),[90]);assert.deepEqual(nearestReferences(levels,null),[]);
});
test('dense categories group by candle and label switch controls all text',()=>{
 const events=[{time:2,title:'Cross'},{time:1,title:'Hammer',category:'CANDLE WATCH'},{time:1,title:'Watch',category:'PATTERN WATCH'}];
 const markers=compactMarkers(events);assert.equal(markers.length,2);assert.ok(markers.every(m=>m.text===''));assert.equal(compactMarkers(events,true)[0].text,'2 events');assert.equal(compactMarkers(events,true)[1].text,'Cross');
 assert.equal(eventFamily(events[1]),'Candle patterns');assert.equal(eventFamily(events[2]),'Indicator watches');assert.equal(eventFamily({category:'SETUP'}),'Setup changes');
});
test('clean preset suppresses clutter; saved preferences reject invalid types',()=>{
 assert.equal(chartPreset('Clean').signals,false);assert.equal(chartPreset('Clean').sma50,false);assert.equal(chartPreset('Clean').nearest,true);assert.equal(chartPreset('Levels').opening,true);
 globalThis.localStorage={getItem:()=>'{"overlays":{"signals":"yes","ema":false,"unknown":true},"momentum":"INVALID","compare":true}'};
 const p=readChartPreferences();assert.equal(p.overlays.signals,false);assert.equal(p.overlays.ema,false);assert.equal(p.overlays.unknown,undefined);assert.equal(p.momentum,'RSI');assert.equal(p.compare,true);
 globalThis.localStorage={getItem:()=>{throw Error('storage blocked');}};assert.equal(readChartPreferences().momentum,'RSI');delete globalThis.localStorage;
});
