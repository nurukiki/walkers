import assert from 'node:assert/strict';
import test from 'node:test';
import { isFramingReady, judgeFraming } from '../static/framing.ts';

test('automatic readiness requires a live preview and detected framing', () => {
  assert.equal(isFramingReady('unavailable', true), false);
  assert.equal(isFramingReady('unavailable', false), false);
  assert.equal(isFramingReady('ready', true), true);
  assert.equal(isFramingReady('not-visible', true), false);
  assert.equal(isFramingReady('ready', false), false);
  assert.equal(isFramingReady('loading', true), false);
});

function pose({ x = 0.5, shoulders = 0.32, heels = 0.85 } = {}) {
  const p = [];
  for (const [i, y] of [[11, shoulders], [12, shoulders], [23, 0.55], [24, 0.55], [29, heels], [30, heels]]) {
    p[i] = { x, y, visibility: 0.95 };
  }
  return p;
}

test('ready requires a visible full body centered at an appropriate scale', () => {
  assert.equal(judgeFraming([pose()], 'front'), 'ready');
  assert.equal(judgeFraming([], 'front'), 'not-visible');
  assert.equal(judgeFraming([pose({ x: 0.14 })], 'front'), 'off-center');
  assert.equal(judgeFraming([pose({ heels: 0.63 })], 'front'), 'too-far');
  assert.equal(judgeFraming([pose({ shoulders: 0.12 })], 'front'), 'too-close');
});

test('side framing allows self-occlusion but not both feet out of view', () => {
  const p = pose();
  p[30].visibility = 0.25;
  assert.equal(judgeFraming([p], 'front'), 'not-visible');
  assert.equal(judgeFraming([p], 'side'), 'ready');
  p[29].visibility = 0;
  assert.equal(judgeFraming([p], 'side'), 'not-visible');
});
