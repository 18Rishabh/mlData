import {test} from 'node:test';
import assert from 'node:assert/strict';
import {historyLines} from '../src/watchHistory.mjs';

test('empty or missing history', () => {
  assert.deepEqual(historyLines(null), []);
  assert.deepEqual(historyLines({sides: {CE: {signals: 0}, PE: {signals: 0}}}),
    ['No CE or PE watch has been recorded for this index yet.']);
});

test('counts are shown as x of n with a small-sample warning', () => {
  const [line] = historyLines({sides: {CE: {signals: 4, sample_status: 'TOO_FEW', '30m': {measured: 3,
    index_right_way_share: 0.667, option_profit_share: 0.333, median_option_result_pct: -8}}}});
  assert.match(line, /^CE WATCH: 4 past signals, 3 measured after 30 min/);
  assert.match(line, /right way 2 of 3 times/);
  assert.match(line, /made money 1 of 3 times \(median -8%\)/);
  assert.match(line, /Too few signals to rely on\./);
});

test('unmeasured and unknown option results are not shown as zero', () => {
  const [line] = historyLines({sides: {PE: {signals: 1, sample_status: 'TOO_FEW', '30m': {measured: 0}}}});
  assert.match(line, /none measured after 30 min yet/);
  const [other] = historyLines({sides: {PE: {signals: 2, sample_status: 'ENOUGH', '30m': {measured: 2,
    index_right_way_share: 0.5, option_profit_share: null}}}});
  assert.doesNotMatch(other, /made money/);
  assert.doesNotMatch(other, /Too few/);
});
