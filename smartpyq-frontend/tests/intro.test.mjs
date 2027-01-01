import test from 'node:test';
import assert from 'node:assert/strict';
import { decideIntro, markIntroSeen, INTRO_STORAGE_KEY, INTRO_DURATION_MS, INTRO_FADE_MS } from '../src/lib/intro.js';

const fakeStorage = (initial = {}) => {
  const map = new Map(Object.entries(initial));
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    map,
  };
};

test('intro shows on first visit only', () => {
  const storage = fakeStorage();
  assert.equal(decideIntro({ storage }), 'show');
  assert.equal(markIntroSeen(storage), true);
  assert.equal(storage.map.get(INTRO_STORAGE_KEY), '1');
  assert.equal(decideIntro({ storage }), 'skip-seen');
});

test('intro never replays for a returning visitor', () => {
  const storage = fakeStorage({ [INTRO_STORAGE_KEY]: '1' });
  assert.equal(decideIntro({ storage }), 'skip-seen');
});

test('intro is skipped entirely with prefers-reduced-motion', () => {
  assert.equal(decideIntro({ storage: fakeStorage(), prefersReducedMotion: true }), 'skip-reduced-motion');
});

test('intro is skipped when storage is unavailable or throws', () => {
  assert.equal(decideIntro({}), 'skip-storage-unavailable');
  assert.equal(decideIntro({ storage: null }), 'skip-storage-unavailable');
  const throwing = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); } };
  assert.equal(decideIntro({ storage: throwing }), 'skip-storage-unavailable');
  assert.equal(markIntroSeen(throwing), false);
  assert.equal(markIntroSeen(null), false);
});

test('intro lasts about one second including fade-out', () => {
  assert.equal(INTRO_DURATION_MS, 1000);
  assert.ok(INTRO_FADE_MS > 0 && INTRO_FADE_MS < INTRO_DURATION_MS);
});
