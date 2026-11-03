import {test} from 'node:test';
import assert from 'node:assert/strict';
import {pivotOverlays,revealDetails} from '../src/technicalPresentation.mjs';
test('nearest pivots bracket the actual close without mutation',()=>{
 const p={method:'Classic',source_date:'2026-09-21',levels:[{name:'R1',price:110},{name:'P',price:100},{name:'S1',price:90},{name:'bad',price:null}]};
 assert.deepEqual(pivotOverlays(p,100).map(l=>l.price),[100,110]);
 assert.deepEqual(pivotOverlays(p,120).map(l=>l.price),[110]);
 assert.equal(pivotOverlays(p,100,true).length,3);
 assert.equal(p.levels[0].kind,undefined);
 assert.deepEqual(pivotOverlays(p,null),[]);
 assert.deepEqual(pivotOverlays(null,100),[]);
});
test('explanation navigation reveals ancestors and focuses summary',()=>{
 const outer={tagName:'DETAILS',open:false,parentElement:null};
 let focused=false,scrolled=false;
 const target={tagName:'DETAILS',parentElement:outer,querySelector:()=>({focus:()=>{focused=true;}}),scrollIntoView:()=>{scrolled=true;}};
 revealDetails(target);assert.ok(outer.open&&target.open&&focused&&scrolled);revealDetails(null);
});
