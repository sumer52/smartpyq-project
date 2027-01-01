import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { legacyDemoData as pyqData, pyqYears } from '../src/data/pyqData.js';
import { mergeAcademicCatalog, yearCountsFor } from '../src/lib/academicCatalog.js';
import { DEMO_NOTICE, SAMPLE_PATTERN, isDemoPaper, paperCountLabel, realFirst, splitPaperCounts } from '../src/lib/demoPaper.js';

test('backend demo taxonomy mirrors pyqData exactly (all streams/subjects)', () => {
  const taxonomy = JSON.parse(readFileSync(new URL('../../app/data/demo_taxonomy.json', import.meta.url), 'utf8'));
  assert.deepEqual(taxonomy.pyq_years, pyqYears);
  const fromJs = Object.values(pyqData.streams).map((stream) => ({
    id: stream.id,
    name: stream.displayName,
    specializations: Object.values(stream.specializations).map((spec) => ({
      id: spec.id, name: spec.displayName, semesters: spec.semesters,
    })),
  }));
  assert.deepEqual(taxonomy.streams, fromJs);
  const slots = taxonomy.streams.reduce(
    (sum, stream) => sum + stream.specializations.reduce(
      (inner, spec) => inner + Object.values(spec.semesters).reduce((n, subjects) => n + subjects.length, 0), 0), 0);
  assert.equal(taxonomy.streams.length, 4);
  assert.equal(slots, 459);
  assert.equal(slots * 5, 2295); // x demo years 2023-2027
});

test('demo detection covers flag, tags, title and description fallbacks', () => {
  assert.equal(isDemoPaper({ is_demo: true }), true);
  assert.equal(isDemoPaper({ is_demo: false, tags: ['demo'] }), false);
  assert.equal(isDemoPaper({ tags: ['demo-catalog'] }), true);
  assert.equal(isDemoPaper({ title: 'Demo paper — Auditing (2025 slot)' }), true); // legacy rows
  assert.equal(isDemoPaper({ title: 'Auditing (B.Com General, Semester 5, 2025)', description: DEMO_NOTICE, file_name: 'sample-paper-auditing-2025.pdf' }), true);
  assert.equal(isDemoPaper({ description: DEMO_NOTICE }), true);
  assert.equal(isDemoPaper({ title: 'Mathematics PYQ 2025', tags: [] }), false);
});

test('real papers always show before demo papers', () => {
  const papers = [{ id: 1, is_demo: true }, { id: 2, is_demo: false }, { id: 3, is_demo: true }];
  assert.deepEqual(realFirst(papers).map((p) => p.id), [2, 1, 3]);
  assert.deepEqual(splitPaperCounts(papers), { total: 3, real: 1, demo: 2 });
});

test('count labels never count demo as real', () => {
  assert.equal(paperCountLabel({ paper_count: 0, real_paper_count: 0, demo_paper_count: 0 }),
    'Coming soon — no papers yet');
  assert.equal(paperCountLabel({ paper_count: 5, real_paper_count: 0, demo_paper_count: 5 }),
    'Sample only — no real papers yet · 5 sample');
  assert.equal(paperCountLabel({ paper_count: 7, real_paper_count: 2, demo_paper_count: 5 }),
    '2 real · 5 sample');
  assert.equal(paperCountLabel({ paper_count: 1, real_paper_count: 1, demo_paper_count: 0 }),
    '1 real paper');
  // Older backend without the split: plain total, no invented breakdown.
  assert.equal(paperCountLabel({ paper_count: 5, real_paper_count: null, demo_paper_count: null }),
    '5 papers');
});

test('catalog merge carries the real/demo split at every level', () => {
  const raw = {
    paper_count: 6, real_paper_count: 1, demo_paper_count: 5,
    streams: [{
      name: 'BCA', paper_count: 6, real_paper_count: 1, demo_paper_count: 5,
      specializations: [{
        name: 'General', paper_count: 6, real_paper_count: 1, demo_paper_count: 5,
        semesters: [{
          name: 'sem1', paper_count: 6, real_paper_count: 1, demo_paper_count: 5,
          subjects: [{ name: 'Mathematics', paper_count: 6, real_paper_count: 1, demo_paper_count: 5 }],
        }],
      }],
    }],
  };
  const tree = mergeAcademicCatalog(raw);
  const bca = tree.find((s) => s.name === 'BCA');
  assert.equal(bca.real_paper_count, 1);
  assert.equal(bca.demo_paper_count, 5);
  const subject = bca.specializations.find((sp) => sp.name === 'General').semesters[0].subjects
    .find((s) => s.name === 'Mathematics');
  assert.equal(paperCountLabel(subject), '1 real · 5 sample');
  // A stream absent from the live catalog stays honestly empty.
  const bba = tree.find((s) => s.name === 'BBA');
  assert.equal(bba.paper_count, 0);
});

test('year counts split real and demo', () => {
  const counts = yearCountsFor([
    { year: 2025, is_demo: false },
    { year: 2025, is_demo: true },
    { year: 2024, is_demo: true },
  ]);
  assert.deepEqual(counts, {
    2025: { total: 2, real: 1, demo: 1 },
    2024: { total: 1, real: 0, demo: 1 },
  });
});

test('sample notice is small and pattern is OU 80 marks for all streams', () => {
  assert.equal(DEMO_NOTICE, 'Sample paper — not a real Osmania University paper.');
  assert.match(SAMPLE_PATTERN, /answer any 5 of 8 \(4 marks each, 20 marks\)/);
  assert.match(SAMPLE_PATTERN, /answer 5 of 10 \(12 marks each, 60 marks\)/);
  assert.match(SAMPLE_PATTERN, /Total 80 marks/);
  assert.match(SAMPLE_PATTERN, /may vary by subject and regulation/);
});
