import test from 'node:test';
import assert from 'node:assert/strict';
import {chartEvents,eventMarkers} from '../src/chartEvents.mjs';
function fixture(){const t=Date.parse('2026-09-24T04:00:00Z')/1000;return {chart_bars:{'5':[0,1,2].map(i=>({time:new Date((t+i*300)*1000).toISOString(),close:100}))},chart_emas:{'5':{'20':[0,1,2].map((i)=>({time:t+i*300,value:[99,101,99][i]}))}},chart_technicals:{'5':{sma50:[0,1,2].map(i=>({time:t+i*300,value:100})),rsi:[0,1,2].map(i=>({time:t+i*300,value:[45,60,40][i]})),adx:[0,1,2].map(i=>({time:t+i*300,value:18}))}}};}
test('historical chart crosses are symmetric and known only at close',()=>{const r=fixture(),events=chartEvents(r,'5').filter(e=>e.pane==='price');assert.equal(events.length,2);assert.equal(events[0].direction,'UP');assert.equal(events[1].direction,'DOWN');assert.equal(events[0].known_at,(events[0].time+300)*1000);assert.match(events[0].evidence[0],/RSI 60/);assert.match(events[0].cautions[0],/not established/);});
test('missing warmup and gaps never invent a crossover',()=>{const r=fixture();r.chart_bars['5'].splice(1,1);assert.equal(chartEvents(r,'5').length,0);assert.equal(chartEvents({chart_bars:{'5':fixture().chart_bars['5']}},'5').length,0);});
test('markers group simultaneous events and retain mixed direction',()=>{const markers=eventMarkers([{time:1,direction:'UP',name:'A'},{time:1,direction:'DOWN',name:'B'}]);assert.equal(markers.length,1);assert.equal(markers[0].shape,'circle');assert.equal(markers[0].text,'2 crosses');});
test('backend patterns use distinct squares and retain known-at and explanation',()=>{
 const r=fixture(),time=Date.parse(r.chart_bars['5'][1].time)/1000;
 r.indicator_signals={'5':{pattern_history:[{key:'BB_RSI_STRETCH_LOW',title:'RSI + lower-band stretch',stage:'STRETCH',time,observed_at:new Date((time+300)*1000).toISOString(),direction:'NEUTRAL',message:'RSI below 24',next_check:'Wait for recovery',evidence:['RSI 23'],cautions:['Not a reversal']}]}};
 const e=chartEvents(r,'5').find(e=>e.category==='PATTERN WATCH');assert.ok(e);assert.equal(e.known_at,(time+300)*1000);
 assert.equal(e.direction,'NEUTRAL');const marker=eventMarkers([e])[0];assert.equal(marker.shape,'square');assert.equal(marker.color,'#c59fff');assert.match(marker.text,/stretch/);
 r.chart_bars['5']=[];assert.equal(chartEvents(r,'5').length,0);
});

test('candle annotations retain category and cyan named markers',()=>{
 const r=fixture(),time=Date.parse(r.chart_bars['5'][1].time)/1000;
 r.indicator_signals={'5':{candle_history:[{category:'CANDLE WATCH',key:'HAMMER',title:'Hammer',stage:'FORMED',time,observed_at:new Date((time+300)*1000).toISOString(),direction:'UP'}]}};
 const e=chartEvents(r,'5').find(e=>e.category==='CANDLE WATCH');assert.ok(e);
 const m=eventMarkers([e])[0];assert.equal(m.color,'#70d7ef');assert.equal(m.text,'Hammer');
});
