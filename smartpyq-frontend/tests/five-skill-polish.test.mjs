import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (path) => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('Study desk preserves one search and readable compact layouts', () => {
  const home = read('src/pages/HomePage.jsx');
  const css = read('src/pages/HomePage.css');
  assert.match(home, /<form onSubmit=\{search\}/);
  assert.doesNotMatch(home, /className="study-hero__actions"/);
  assert.match(css, /text-wrap: balance/);
  assert.match(css, /@media \(max-width: 360px\)\s*\{\s*\.study-home \.study-course-grid, \.academic-fields \{ grid-template-columns: minmax\(0,1fr\)/);
  assert.match(css, /\.academic-fields select \{ font-size: 16px; \}/);
  assert.match(css, /\.study-selection-status button \{[^}]*min-height:44px/);
});

test('AI composer keeps keyboard focus visible and mobile starter targets at 44px', () => {
  const css = read('src/pages/AIPage.css');
  assert.match(css, /\.ai-composer-box:has\(#ai-page-message:focus-visible\) \{ outline: 2px solid var\(--ai-accent\)/);
  assert.match(css, /\.ai-mobile-starters button \{ font-size: 13px; min-height: 44px/);
  assert.match(css, /\.ai-mobile-mode select \{ width: 99px;[^}]*min-height: 44px; font-size: 16px/);
});
