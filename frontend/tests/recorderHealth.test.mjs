import test from 'node:test';
import assert from 'node:assert/strict';
import {recorderStatusLabel,nullRateText,ageText} from '../src/recorderHealth.mjs';

test('recorder status labels are plain and never claim recording without fresh rows', () => {
  assert.equal(recorderStatusLabel('recording').text, 'Recording');
  assert.equal(recorderStatusLabel('stale').tone, 'warn');
  assert.equal(recorderStatusLabel('unknown-value').text, 'Status unknown');
});

test('missing bid/ask is shown as missing, not as zero', () => {
  assert.equal(nullRateText(0.25), '25% of bid/ask prices missing in the latest chain');
  assert.equal(nullRateText(null), 'Not available');
  assert.equal(nullRateText(undefined), 'Not available');
});

test('age text handles unknown time', () => {
  assert.equal(ageText(30), '30 seconds ago');
  assert.equal(ageText(600), '10 minutes ago');
  assert.equal(ageText(null), 'Time unknown');
});
