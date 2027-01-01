import test from 'node:test';
import assert from 'node:assert/strict';
import { buildNavItems, buildMobileNavItems, isNavItemActive } from '../src/lib/navItems.js';
import { studyLink, studyNavigation, paperStudyLabel, validPaperIds } from '../src/lib/studyLinks.js';
import { isDemoPaper } from '../src/lib/demoPaper.js';

test('laptop nav: Home | PYQ Library | Repeated Questions | Search | AI Assistant | Contribute', () => {
  assert.deepEqual(buildNavItems(false).map((i) => i.name),
    ['Home', 'PYQ Library', 'Repeated Questions', 'Search', 'AI Assistant', 'Contribute']);
  const byName = Object.fromEntries(buildNavItems(false).map((i) => [i.name, i.href]));
  assert.equal(byName['Practice'], undefined);
  assert.equal(byName['Repeated Questions'], '/repeated-questions');
  assert.equal(byName['Contribute'], '/contribute');
});

test('phone nav: Home | PYQ | Repeated | Search | AI (5 thumb targets)', () => {
  assert.deepEqual(buildMobileNavItems().map((i) => i.name),
    ['Home', 'PYQ', 'Repeated', 'Search', 'AI']);
});

test('active tab: exactly one section is highlighted per route', () => {
  const items = buildNavItems(false);
  const active = (path) => items.filter((i) => isNavItemActive(i, path)).map((i) => i.name);
  assert.deepEqual(active('/'), ['Home']);
  assert.deepEqual(active('/contribute'), ['Contribute']);
  assert.deepEqual(active('/paper/12'), ['PYQ Library']);
  assert.deepEqual(active('/repeated-questions'), ['Repeated Questions']);
  assert.deepEqual(active('/ai'), ['AI Assistant']);
});

test('study links never expose internal paper IDs in URL or prompt', () => {
  const nav = studyNavigation('analysis', paperStudyLabel('Analyze', { subject: 'Computer Science', semester: 'sem5', years: [2023] }), [1, 2, 3]);
  assert.ok(!/1,2,3|paper ids/i.test(nav.to));
  assert.deepEqual(nav.state.studyPaperIds, [1, 2, 3]);
  assert.match(nav.to, /Computer/);
  assert.ok(!studyLink('plan', 'Plan my exam').includes('papers='));
  assert.deepEqual(validPaperIds('4, 4, x, -1, 5'), [4, 5]);
});

test('demo papers are detected by flag, with tag fallback for old payloads', () => {
  assert.equal(isDemoPaper({ is_demo: true }), true);
  assert.equal(isDemoPaper({ is_demo: false, tags: ['demo'] }), false);
  assert.equal(isDemoPaper({ tags: ['demo'] }), true);
  assert.equal(isDemoPaper({ title: 'Mathematics 2024' }), false);
  assert.equal(isDemoPaper(null), false);
});
