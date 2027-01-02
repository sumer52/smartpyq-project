import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
const read = p => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('matte copper and brass theme and keyboard focus are present', () => {
  const css = read('src/index.css');
  assert.match(css, /--color-surface: #151515/);
  assert.match(css, /--action-primary: #C18B6B/);
  assert.match(css, /--nav-active: #B9AA91/);
  assert.match(css, /--academic-accent: #C6A35F/);
  assert.match(css, /sliding-nav__pill, .mtb .sliding-nav__pill \{ background: var\(--nav-active\)/);
  assert.match(read('src/pages/HomePage.css'), /color: var\(--academic-accent\)/);
  assert.match(css, /--action-ink: #151515/);
  assert.match(css, /prefers-reduced-motion: reduce/);
  assert.match(css, /outline: 2px solid var\(--action-hover\)/);
  assert.match(css, /\.sp-glow__accent \{ display: none/);
});
test('Lucide is the sole installed icon library and no Heroicons imports remain', () => {
  const walk = dir => readdirSync(dir, {withFileTypes: true}).flatMap(e => e.isDirectory() ? walk(new URL(e.name + '/', dir)) : /\.(jsx|js)$/.test(e.name) ? [new URL(e.name, dir)] : []);
  const packageJson = JSON.parse(read('package.json'));
  assert.ok(packageJson.dependencies['lucide-react']);
  assert.ok(!packageJson.dependencies['@heroicons/react']);
  for (const file of walk(new URL('../src/', import.meta.url))) assert.doesNotMatch(readFileSync(file, 'utf8'), /@heroicons\/react/);
});

test('AI subject catalogue remains available without overwhelming the welcome screen', () => {
  const jsx = read('src/pages/AIPage.jsx');
  assert.match(jsx, /subjectsWithPapers\.slice\(0, 6\)/);
  assert.match(jsx, /subjectsWithPapers\.slice\(6\)/);
  assert.match(jsx, /<details className="ai-subject-more">/);
});

test('AI paper metadata styling does not reduce the sample badge contrast', () => {
  assert.match(read('src/index.css'), /\.ai-available__papers \.ai-paper-meta/);
  assert.doesNotMatch(read('src/index.css'), /\.ai-available__papers span\s*\{/);
});

test('mineral graphite uses a stable shared canvas and responsive edge texture', () => {
  const css = read('src/index.css');
  const app = read('src/App.jsx');
  assert.match(app, /<div className="study-atmosphere" aria-hidden="true" \/>/);
  assert.doesNotMatch(app, /study-atmosphere__light|study-atmosphere__lines/);
  assert.match(css, /\.study-atmosphere \{[\s\S]*?position: fixed;[\s\S]*?pointer-events: none;[\s\S]*?background-image: linear-gradient/);
  assert.match(css, /\.study-atmosphere::before \{[\s\S]*?background-size: 24px 24px;[\s\S]*?mask-image:/);
  assert.match(css, /@media \(max-width: 767px\), \(prefers-reduced-motion: reduce\) \{[\s\S]*?\.study-atmosphere::before \{ display: none; \}/);
  assert.match(css, /background-color: #2B2B2B;/);
  assert.match(css, /linear-gradient\(118deg, #383838 0%, #303030 30%, #252525 65%, #2C2C2C 100%\)/);
  assert.doesNotMatch(css, /study-atmosphere-settle/);
});
