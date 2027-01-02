import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

// Theme decision changed by the user on 2027-01-02: light cream (Theme 1)
// replaced the dark theme this test originally guarded. The finishing and
// accessibility checks below are kept, retargeted at the cream surface.
test('look-good: light cream theme and one font are preserved', () => {
  const css = read('src/index.css');
  assert.match(css, /--color-surface:\s*#FFFFFF/);
  assert.match(css, /--font-sans: 'IBM Plex Sans Variable'/);
  assert.doesNotMatch(css, /oxanium|fraunces/i);
});

test('look-good: finishing details are themed for the cream surface', () => {
  const css = read('src/index.css');
  assert.match(css, /::selection\{background:#FED7AA;color:#7C2D12\}/);
  assert.match(css, /input::placeholder,textarea::placeholder\{color:#5B6779/);
  assert.match(css, /scrollbar-color:#E8CFA3 transparent/);
  assert.match(css, /\.btn, \.btn-xs, \.btn-sm, \.btn-lg \{ min-height: 44px; \}/);
});

test('look-good: no leftover dark-theme tokens in ui primitives', () => {
  for (const rel of ['src/components/ui/button.jsx', 'src/components/ui/badge.jsx']) {
    const src = read(rel);
    assert.doesNotMatch(src, /#200f06|#15121B|246,135,78/, `${rel} still has a dark-theme token`);
    assert.match(src, /ring-offset-\[#FFF8EC\]/);
  }
});

test('look-good: hover-only and copy controls work without a mouse', () => {
  assert.match(read('src/components/AnswerView.jsx'), /group-focus-within:opacity-100/);
  const md = read('src/components/chat/ChatMarkdown.jsx');
  assert.match(md, /min-h-8 rounded-md px-2 py-1 text-xs/);
  assert.match(md, /focus-visible:outline-2/);
});
