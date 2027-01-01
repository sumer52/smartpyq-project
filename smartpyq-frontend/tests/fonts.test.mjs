import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

function walk(dir) {
  return readdirSync(join(root, dir), { withFileTypes: true }).flatMap((entry) => {
    const rel = join(dir, entry.name);
    return entry.isDirectory() ? walk(rel) : [rel];
  });
}

test('one font everywhere: no Oxanium or Fraunces anywhere in the frontend', () => {
  const files = [
    ...walk('src'),
    'index.html',
    'public/sw.js',
    'public/smartpyq-logo.svg',
  ].filter((rel) => /\.(css|jsx?|html|svg)$/.test(rel));
  assert.ok(files.length > 50, 'audit should cover the whole frontend');
  for (const rel of files) {
    assert.doesNotMatch(read(rel), /oxanium|fraunces/i, `${rel} still references a removed font`);
  }
  assert.equal(existsSync(join(root, 'public/fonts/oxanium-latin.woff2')), false);
  assert.equal(existsSync(join(root, 'public/fonts/oxanium-latin-ext.woff2')), false);
});

test('IBM Plex Sans Variable is the body, heading, wordmark and form font', () => {
  const css = read('src/index.css');
  assert.match(css, /--font-body: 'IBM Plex Sans Variable'/);
  assert.match(css, /--font-sans: 'IBM Plex Sans Variable'/);
  assert.match(css, /h1, h2, h3, h4, h5, h6, \.font-display \{ font-family: var\(--font-body\); font-weight: var\(--fw-heading\)/);
  assert.match(css, /\.fh__wordmark \{\s+font-family: var\(--font-body\);/);
  assert.match(css, /button, input, select, textarea \{ font-family: inherit; \}/);
  assert.match(css, /\.study-home h1, \.study-home h2, main h1 \{ font-family: var\(--font-body\)/);
  assert.doesNotMatch(css, /@font-face/);
  const ai = read('src/pages/AIPage.css');
  assert.match(ai, /\.ai-welcome h2 \{ font-family: var\(--font-body\)/);
  assert.match(read('src/main.jsx'), /@fontsource-variable\/ibm-plex-sans/);
});
