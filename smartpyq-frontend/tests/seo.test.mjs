// SEO + contribute-push regression tests.
//
// Pins the honesty rules: every route gets its own title/canonical (no page
// inherits the home canonical), sample papers are labelled in meta and kept
// out of the sitemap/index, structured data carries no fake ratings, and
// the contribute flow asks for right-to-share consent.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { routeMetaFor } from '../src/lib/seo.js';
import {
  STATIC_PAGES, buildRobots, buildSitemap, paperAndLandingUrls, streamLandingUrls,
} from '../scripts/generate-sitemap.mjs';

test('every main route has its own title, description and canonical path', () => {
  const routes = ['/', '/pyq', '/repeated-questions', '/search', '/ai', '/contribute', '/analyze', '/faq'];
  const titles = new Set();
  for (const route of routes) {
    const meta = routeMetaFor(route);
    assert.ok(meta.title.length > 5, route);
    assert.ok(meta.description.length > 40, route);
    assert.equal(meta.path, route, route);
    assert.ok(!meta.noindex, route);
    titles.add(meta.title);
  }
  assert.equal(titles.size, routes.length, 'titles must be unique per route');
});

test('library subject/semester landing meta names the scope and labels samples', () => {
  const meta = routeMetaFor('/pyq', '?stream=bsc&specialization=MSCS&semester=sem3&subject=Computer%20Science');
  assert.match(meta.title, /Computer Science/);
  assert.match(meta.title, /B\.Sc/);
  assert.match(meta.title, /Semester 3/);
  assert.match(meta.description, /sample/i);
  assert.equal(meta.path, '/pyq?stream=bsc&specialization=MSCS&semester=sem3&subject=Computer+Science');
  assert.equal(meta.jsonLd['@type'], 'BreadcrumbList');
});

test('search-result and private routes are noindex with a clean canonical', () => {
  const search = routeMetaFor('/search', '?q=dbms');
  assert.equal(search.noindex, true);
  assert.equal(search.path, '/search');
  for (const route of ['/admin', '/admin/login', '/profile', '/practice', '/no-such-page']) {
    assert.equal(routeMetaFor(route).noindex, true, route);
  }
  // Paper detail sets its own meta from the loaded paper.
  assert.equal(routeMetaFor('/paper/12'), null);
});

test('sitemap lists real papers and real scopes only, never sample papers', () => {
  const papers = [
    { id: 9, is_demo: false, stream: 'B.Sc', semester: 'sem5', subject: 'Mathematics', created_at: '2026-01-01' },
    { id: 100, is_demo: true, stream: 'B.Com', semester: 'sem1', subject: 'Accounting - I' },
    { id: 101, is_demo: true, stream: 'BCA', semester: 'sem2', subject: 'DBMS' },
  ];
  const { paperUrls, landingUrls } = paperAndLandingUrls(papers, 'https://example.test');
  assert.deepEqual(paperUrls.map((u) => u.loc), ['https://example.test/paper/9']);
  assert.ok(landingUrls.every((u) => u.loc.includes('Mathematics') || u.loc.includes('sem5')));
  assert.ok(!landingUrls.some((u) => u.loc.includes('B.Com') || u.loc.includes('DBMS')));

  const sitemap = buildSitemap([...streamLandingUrls('https://example.test'), ...landingUrls, ...paperUrls], 'https://example.test', '2027-01-01');
  assert.ok(!sitemap.includes('/practice'), 'removed Practice route must not be submitted');
  assert.ok(sitemap.includes('https://example.test/contribute'));
  assert.ok(sitemap.includes('https://example.test/pyq?stream=bsc'));
  assert.ok(!sitemap.includes('/paper/100'));
  assert.ok(STATIC_PAGES.every((page) => page.path !== '/practice'));
});

test('robots.txt blocks private routes and points at the sitemap', () => {
  const robots = buildRobots('https://example.test');
  for (const blocked of ['/admin', '/profile', '/upload', '/my-papers']) {
    assert.ok(robots.includes(`Disallow: ${blocked}`), blocked);
  }
  assert.ok(robots.includes('Sitemap: https://example.test/sitemap.xml'));
  assert.ok(!robots.includes('Disallow: /contribute'));
});

test('index.html structured data is truthful and twitter meta uses name=', async () => {
  const html = await readFile(new URL('../index.html', import.meta.url), 'utf8');
  assert.ok(!html.includes('property="twitter:'), 'twitter cards use name=, not property=');
  assert.ok(html.includes('name="twitter:card"'));
  const ld = html.match(/<script type="application\/ld\+json"[^>]*>([\s\S]*?)<\/script>/);
  assert.ok(ld, 'site JSON-LD present');
  const data = JSON.parse(ld[1]);
  const types = data['@graph'].map((node) => node['@type']);
  assert.deepEqual(types.sort(), ['Organization', 'WebSite']);
  assert.ok(!/aggregateRating|reviewCount|ratingValue/.test(ld[1]), 'no fake ratings/reviews');
  assert.match(html, /sample papers are labelled separately/i);
});

test('sample paper pages are noindex and carry the contribute CTA', async () => {
  const paperPage = await readFile(new URL('../src/pages/PaperPage.jsx', import.meta.url), 'utf8');
  assert.match(paperPage, /noindex: status === 'missing' \|\| status === 'error' \|\| demo/);
  assert.match(paperPage, /have a real paper\? Upload it/i);
});

test('contribute flow requires right-to-share consent and warns on duplicates', async () => {
  const stepper = await readFile(new URL('../src/components/UploadStepper.jsx', import.meta.url), 'utf8');
  assert.match(stepper, /I confirm this is a genuine question paper and I have the right to share it/);
  assert.match(stepper, /formData\.append\('consent', 'true'\)/);
  assert.match(stepper, /existingReal/);
  assert.match(stepper, /already in the library/);
  const contribute = await readFile(new URL('../src/pages/MySubmissionsPage.jsx', import.meta.url), 'utf8');
  assert.match(contribute, /Admin review/);
  assert.match(contribute, /not public yet/);
});

test('home and library show the sample-only contribute CTA', async () => {
  const home = await readFile(new URL('../src/pages/HomePage.jsx', import.meta.url), 'utf8');
  assert.match(home, /Have a real paper\? Upload it/);
  const library = await readFile(new URL('../src/components/PYQNavigator.jsx', import.meta.url), 'utf8');
  assert.match(library, /Sample only here — no real papers yet/);
  assert.match(library, /Have a real paper\? Upload it/);
});
