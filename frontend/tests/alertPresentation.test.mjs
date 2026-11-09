import {test} from 'node:test';
import assert from 'node:assert/strict';
import {groupLevelEvents,levelState,shortObservation} from '../src/alertPresentation.mjs';

test('failed breaks keep the actual return direction without becoming entry signals',()=>{
 assert.equal(levelState('FAILED BREAK BELOW').label,'Returned above');
 assert.equal(levelState('FAILED BREAK BELOW').direction,'up');
 assert.match(levelState('FAILED BREAK BELOW').meaning,/does not confirm/);
 assert.equal(levelState('FAILED BREAK ABOVE').direction,'down');
 assert.equal(levelState('REJECTED TEST ABOVE').direction,'down');
 assert.equal(levelState('HELD TEST BELOW').direction,'up');
});
test('timeframes stay separate, source order and precision are preserved without mutation',()=>{
 const rows=[{minutes:15,name:'DEMA20',state:'FAILED BREAK BELOW',price:77274},
 {minutes:5,name:'DEMA10',state:'CLOSED ABOVE',price:77263.98},
 {minutes:5,name:'DEMA20',state:'CLOSED ABOVE',price:77272.23}];
 const before=structuredClone(rows),groups=groupLevelEvents(rows);
 assert.deepEqual(groups.map(g=>g.minutes),[5,15]);
 assert.equal(groups[0].rows[0].price,77263.98);
 assert.equal(groups[0].summary,'Price closed above 2 references.');
 assert.equal(groups[1].summary,'Moves below 1 reference did not hold.');
 assert.deepEqual(rows,before);
});
test('mixed observations and unknown states do not infer a common direction',()=>{
 const groups=groupLevelEvents([{minutes:5,state:'CLOSED ABOVE'},{minutes:5,state:'CLOSED BELOW'},null,{state:'NEW STATE'}]);
 assert.match(groups[0].summary,/separate observations/);
 assert.equal(groups[1].minutes,null);
 assert.equal(levelState('NEW STATE').tone,'unknown');
 assert.equal(levelState('NEW STATE').direction,null);
 assert.equal(levelState('constructor').tone,'unknown');
 assert.match(groupLevelEvents([{minutes:5,state:'constructor'}])[0].summary,/separate observations/);
 assert.deepEqual(groupLevelEvents(null),[]);
});
test('whole-sentence summaries keep decimal values and do not cut a qualification mid-sentence',()=>{
 assert.equal(shortObservation('Price 77,263.98 crossed. Not a forecast.'),'Price 77,263.98 crossed.');
 assert.match(shortObservation('A'.repeat(400)),/original message/);
 assert.match(shortObservation(null),/recorded details/);
});
