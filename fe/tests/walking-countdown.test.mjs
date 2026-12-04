import assert from 'node:assert/strict';
import test from 'node:test';
import { scheduleWalkingStart } from '../static/walking-countdown.ts';

test('holds readiness then counts down once, and cancels on readiness loss', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const seen = [];
  const arm = () => scheduleWalkingStart(n => seen.push(n), () => seen.push('start'));
  const cancel = arm();
  t.mock.timers.tick(1999);
  assert.deepEqual(seen, []);
  t.mock.timers.tick(1);
  cancel();
  t.mock.timers.tick(5000);
  assert.deepEqual(seen, [3]);
  arm();
  for (const ms of [2000, 1000, 1000, 1000, 5000]) t.mock.timers.tick(ms);
  assert.deepEqual(seen, [3, 3, 2, 1, 'start']);
});
