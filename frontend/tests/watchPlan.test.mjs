import {test} from 'node:test';
import assert from 'node:assert/strict';
import {planLines, sessionStatus} from '../src/watchPlan.mjs';

test('CE plan reads above/below and shows break-even', () => {
  const l = planLines({side: 'CE', trigger: 25010, invalidation: 24980.5, next_level: 25100,
    break_even: {required_move_points: 12.4, typical_move_points: 58.1, holding_minutes: 30}});
  assert.equal(l.trigger, 'Trigger: index holding above 25,010');
  assert.equal(l.cancel, 'Cancel the idea if the index closes below 24,980.5');
  assert.match(l.breakEven, /about 12 points in 30 min .* about 58 points/);
});

test('PE plan flips direction and missing numbers say unavailable', () => {
  const l = planLines({side: 'PE', trigger: null, invalidation: 25050, next_level: undefined, break_even: null});
  assert.equal(l.trigger, 'Trigger: index holding below unavailable');
  assert.equal(l.cancel, 'Cancel the idea if the index closes above 25,050');
  assert.equal(l.next, 'Next reference level: unavailable');
  assert.equal(l.breakEven, 'Break-even check unavailable.');
  assert.equal(planLines(null), null);
  assert.equal(planLines({side: 'WAIT'}), null);
});

test('session status prefers calendar-aware closed states', () => {
  assert.equal(sessionStatus({open: false, state: 'HOLIDAY', holiday: 'Diwali-Balipratipada', label: 'x'}, 'Live analysis paused'),
    'Market closed: Diwali-Balipratipada');
  assert.equal(sessionStatus({open: false, state: 'WEEKEND', label: 'x'}, 'f'), 'Market closed: weekend');
  assert.equal(sessionStatus({open: true, state: 'OPEN', label: 'x'}, 'Live analysis paused'), 'Live analysis paused');
  assert.equal(sessionStatus(null, 'Connecting'), 'Connecting');
});
