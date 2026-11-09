import {test} from 'node:test';
import assert from 'node:assert/strict';
import {expiryPin, istDate} from '../src/expiryPin.mjs';

// 2026-11-10 10:00 IST = 04:30 UTC
const NOW = new Date('2026-11-10T04:30:00Z');
const rows = [
  {strike: 25900, ce_oi: 100, pe_oi: 300},
  {strike: 25950, ce_oi: 200, pe_oi: 200},
  {strike: 26000, ce_oi: 900, pe_oi: 800},
  {strike: 26050, ce_oi: 500, pe_oi: null},
];

test('istDate converts to the Indian calendar date', () => {
  assert.equal(istDate(new Date('2026-11-09T19:00:00Z')), '2026-11-10');
  assert.equal(istDate(new Date('2026-11-09T18:00:00Z')), '2026-11-09');
});

test('not shown when expiry is not today', () => {
  assert.equal(expiryPin({expiry: '2026-11-17', spot: 26000, rows}, NOW), null);
  assert.equal(expiryPin(null, NOW), null);
});

test('finds largest total OI strike and distance in strike gaps on expiry day', () => {
  const pin = expiryPin({expiry: '2026-11-10', spot: 25970, rows}, NOW);
  assert.equal(pin.strike, 26000);
  assert.equal(pin.distance, -30);
  assert.equal(pin.steps, 0.6);
  assert.equal(pin.near, true);
});

test('rows with missing OI are skipped, never counted as zero', () => {
  const pin = expiryPin({expiry: '2026-11-10', spot: 26050, rows: [{strike: 26050, ce_oi: 10_000, pe_oi: null}, ...rows.slice(0, 2)]}, NOW);
  assert.equal(pin.strike, 25900);
});

test('missing price or OI is reported, not guessed', () => {
  assert.equal(expiryPin({expiry: '2026-11-10', spot: null, rows}, NOW).reason, 'NO_SPOT');
  assert.equal(expiryPin({expiry: '2026-11-10', spot: 26000, rows: [{strike: 26000, ce_oi: null, pe_oi: 1}]}, NOW).reason, 'NO_OI');
});
