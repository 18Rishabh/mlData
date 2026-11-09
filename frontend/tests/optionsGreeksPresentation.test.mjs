import {test} from 'node:test';
import assert from 'node:assert/strict';
import {
  greeksUrl, gexUrl, parseMultiplier, formatCell, formatRupees, reasonText, summaryLine,
} from '../src/optionsGreeksPresentation.mjs';

test('greeks and gex URLs carry symbol, expiry and rate, and omit missing multiplier', () => {
  assert.equal(greeksUrl('', 'NIFTY', '2026-11-12', 0.065),
    '/api/v1/options/greeks?symbol=NIFTY&rate=0.065&expiry=2026-11-12');
  assert.equal(gexUrl('', 'NIFTY', '2026-11-12', null),
    '/api/v1/options/gex?symbol=NIFTY&rate=0.065&sign_model=writers_short_both&expiry=2026-11-12');
  assert.match(gexUrl('', 'NIFTY', null, 75, 'calls_negative'), /multiplier=75/);
  assert.match(gexUrl('', 'NIFTY', null, 75, 'calls_negative'), /sign_model=calls_negative/);
  assert.match(gexUrl('', 'NIFTY', null, 75, 'writers_short_both'), /sign_model=writers_short_both/);
});

test('URL parameters are encoded, not interpolated raw', () => {
  const url = greeksUrl('', 'NIFTY&x=1', '2026-11-12');
  assert.match(url, /symbol=NIFTY%26x%3D1/);
});

test('multiplier input rejects blank, zero, negative and non-numeric values', () => {
  assert.equal(parseMultiplier('75'), 75);
  assert.equal(parseMultiplier(' 65 '), 65);
  assert.equal(parseMultiplier(''), null);
  assert.equal(parseMultiplier('0'), null);
  assert.equal(parseMultiplier('-5'), null);
  assert.equal(parseMultiplier('abc'), null);
});

test('missing values render as a dash, never zero', () => {
  assert.equal(formatCell(null), '–');
  assert.equal(formatCell(undefined), '–');
  assert.equal(formatCell(Number.NaN), '–');
  assert.equal(formatCell(0), '0.00');
  assert.equal(formatRupees(null), '–');
  assert.equal(formatRupees(0), '₹0');
});

test('rupee amounts use lakh and crore for readability', () => {
  assert.equal(formatRupees(1500), '₹1500');
  assert.equal(formatRupees(250000), '₹2.50 lakh');
  assert.equal(formatRupees(-25000000), '-₹2.50 cr');
});

test('reason codes map to plain text and unknown codes are still shown', () => {
  assert.match(reasonText('NO_MULTIPLIER'), /OI multiplier/);
  assert.equal(reasonText('SOMETHING_NEW'), 'Unavailable (SOMETHING_NEW).');
  assert.equal(reasonText(null), null);
});

test('summary line reports forward when ready and reason otherwise', () => {
  assert.equal(summaryLine({status: 'READY', forward: 22501.2, forward_strikes_used: 5}),
    'Forward 22501.2 from 5 strikes.');
  assert.match(summaryLine({status: 'UNAVAILABLE', reason: 'EXPIRED'}), /15:30/);
  assert.equal(summaryLine(null), null);
});

test('gexReading explains the Indian default and finds the strike with the most pressure', async () => {
  const {gexReading} = await import('../src/optionsGreeksPresentation.mjs');
  const r = gexReading({status: 'READY', sign_model: 'writers_short_both', total_gex: -900,
    rows: [{strike: 22400, net_gex: -200}, {strike: 22500, net_gex: -600}, {strike: 22600, net_gex: null}]});
  assert.match(r.line, /short both calls and puts/);
  assert.equal(r.topStrike, 22500);
  assert.equal(r.topGex, -600);
});

test('gexReading reads the total sign for other conventions and skips missing legs', async () => {
  const {gexReading} = await import('../src/optionsGreeksPresentation.mjs');
  assert.match(gexReading({status: 'READY', sign_model: 'calls_positive', total_gex: 5, rows: []}).line, /calmer/);
  assert.match(gexReading({status: 'READY', sign_model: 'calls_positive', total_gex: -5, rows: []}).line, /bigger/);
  const none = gexReading({status: 'PARTIAL', sign_model: 'calls_positive', total_gex: 1, rows: [{strike: 1, net_gex: null}]});
  assert.equal(none.topStrike, null);
  assert.equal(gexReading({status: 'UNAVAILABLE', total_gex: null}), null);
  assert.equal(gexReading(null), null);
});
