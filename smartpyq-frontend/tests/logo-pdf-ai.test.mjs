import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('logo mark visible navy/orange, no white-on-cream', () => {
  const svg = read('../public/smartpyq-mark.svg');
  assert.match(svg, /#1E2A44/); assert.doesNotMatch(svg, /#F7F6FC/);
});
test('print PDF shows syllabus dialog only', () => {
  const css = read('../src/index.css');
  assert.match(css, /\.syllabus-dialog,\.syllabus-dialog \*\{visibility:visible\}/);
});
test('AI empty state compact no-scroll, chatbot composer light', () => {
  assert.match(read('../src/pages/AIPage.css'), /\.ai-stage--empty \.ai-conversation\{overflow:hidden/);
  assert.doesNotMatch(read('../src/components/ChatWidget.jsx'), /bg-\[#282522\]/);
});
test('model paper never empty when topics missing', () => {
  const nav = read('../src/components/PYQNavigator.jsx');
  assert.match(nav, /Unit \{unit\}: write a short note/);
  assert.match(nav, /Unit \{unit\}: discuss one main topic/);
});
