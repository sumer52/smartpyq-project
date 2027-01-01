import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
const token = name => css.match(new RegExp(`--${name}:\\s*(#[0-9a-f]{6})`, 'i'))?.[1];
function luminance(hex) {
  return hex.slice(1).match(/../g).map(x => parseInt(x, 16) / 255)
    .map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4)
    .reduce((sum, x, i) => sum + x * [.2126, .7152, .0722][i], 0);
}
function ratio(a,b) {
  const [high,low] = [luminance(a), luminance(b)].sort((x,y)=>y-x);
  return (high+.05)/(low+.05);
}
test('neutral borders remain subdued against the unchanged midnight palette', () => {
  assert.equal(token('color-surface'), '#15121B');
  assert.equal(token('color-brand-500'), '#7C3AED');
  const tones = ['subtle', 'control', 'hover', 'selected'].map(x => token('color-border-'+x));
  assert.ok(tones.every(x => ratio(x, '#15121B') < 2));
  assert.ok(tones.every((x,i) => !i || luminance(x)>luminance(tones[i-1])));
  assert.ok(ratio(token('text-accent'), '#221E28') > 3);
  assert.match(css, /@layer base\s*{[^}]*border-color: var\(--color-border-subtle\)/);
  assert.match(css, /:focus-visible\s*{\s*outline: 2px solid var\(--text-accent\)/);
  assert.match(css, /\.structured-quiz-option\.is-correct\s*{\s*border-color: var\(--color-success-500\)/);
});
