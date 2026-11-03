import test from 'node:test';
import assert from 'node:assert/strict';
import {zoneDistance,orderedZones} from '../src/zonePresentation.mjs';
test('zone distance is signed, inclusive, and missing is not zero',()=>{
 const z={low:100,high:110};
 assert.equal(zoneDistance(z,90),10);
 assert.equal(zoneDistance(z,120),-10);
 for(const price of [100,105,110])assert.equal(zoneDistance(z,price),0);
 for(const price of [undefined,null,NaN])assert.equal(zoneDistance(z,price),null);
 assert.equal(zoneDistance({low:110,high:100},105),null);
});
test('nearest candidates preserve source order and reject malformed ranges',()=>{
 const zones=[{low:80,high:90},{low:102,high:104},{low:null,high:105}];
 assert.deepEqual(orderedZones(zones,100),[zones[1],zones[0]]);
 assert.equal(zones[0].low,80);
 assert.deepEqual(orderedZones(zones,null),[]);
});
