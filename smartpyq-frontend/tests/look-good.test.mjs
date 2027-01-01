import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

test('look-good: dark theme and one font are preserved', () => {
  const css = read('src/index.css');
  assert.match(css, /--color-surface: #15121B/);
  assert.match(css, /--font-sans: 'IBM Plex Sans Variable'/);
  assert.doesNotMatch(css, /oxanium|fraunces/i);
});

test('look-good: finishing details are themed for the dark surface', () => {
  const css = read('src/index.css');
  assert.match(css, /::selection \{ background: rgba\(124,58,237,\.55\)/);
  assert.match(css, /caret-color: var\(--text-accent\)/);
  assert.match(css, /input::placeholder, textarea::placeholder \{ color: #AFA5BB/);
  assert.match(css, /-webkit-autofill/);
  assert.match(css, /overflow-wrap: break-word/);
  assert.match(css, /scrollbar-color: #4A4455 transparent/);
  assert.match(css, /@media \(forced-colors: active\)/);
  // Mobile tap-target floor must win over the earlier 36px .btn-sm rule.
  assert.match(css, /\.btn-xs, \.btn-sm \{ min-height: 44px; \}/);
});

test('look-good: no leftover warm-theme tokens in ui primitives', () => {
  for (const rel of ['src/components/ui/button.jsx', 'src/components/ui/badge.jsx']) {
    const src = read(rel);
    assert.doesNotMatch(src, /#200f06|246,135,78/, `${rel} still has a warm-theme token`);
    assert.match(src, /ring-offset-\[#15121B\]/);
  }
});

test('look-good: hover-only and copy controls work without a mouse', () => {
  assert.match(read('src/components/AnswerView.jsx'), /group-focus-within:opacity-100/);
  const md = read('src/components/chat/ChatMarkdown.jsx');
  assert.match(md, /min-h-8 rounded-md px-2 py-1 text-xs/);
  assert.match(md, /focus-visible:outline-2/);
});
