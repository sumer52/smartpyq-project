import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { osmaniaStreams } from '../src/data/osmaniaCatalog.js';
import { COMBINATION_STREAMS, SKIPPED_STREAMS, subjectFamily } from '../src/data/combinationStreams.js';
import { getStreams } from '../src/data/pyqData.js';
import { academicScope, groupCourses, mergeAcademicCatalog, resolveAcademic } from '../src/lib/academicCatalog.js';

const streams = getStreams();
const listings = (entry) => Object.values(entry.specializations)
  .flatMap(spec => Object.values(spec.semesters)).flat();

test('course -> stream grouping covers every collected entry plus combinations', () => {
  const groups = groupCourses(mergeAcademicCatalog(null));
  assert.deepEqual(groups.map(g => [g.course, g.streams.length]), [
    ['B.Sc', 8], ['B.Com', 4], ['BA', 1], ['BBA', 2], ['BCA', 1], ['B.Ed', 1], ['B.Pharmacy', 1],
  ]);
  // Existing entries keep their names (routes unchanged).
  for (const entry of Object.values(osmaniaStreams)) {
    assert.equal(streams[entry.id].displayName, entry.displayName);
    assert.deepEqual(listings(streams[entry.id]), listings(entry));
  }
});

test('B.Sc combinations exist with evidence-based subjects only', () => {
  assert.deepEqual(COMBINATION_STREAMS.map(c => c.code), ['MSCS', 'MPC', 'MSDS', 'MPCS', 'MECS', 'BZC']);
  for (const combo of COMBINATION_STREAMS) {
    const entry = streams[combo.id];
    const sourceSubjects = new Set(listings(osmaniaStreams[combo.sourceId]));
    assert.equal(entry.course, 'B.Sc');
    assert.equal(entry.sourceName, osmaniaStreams[combo.sourceId].displayName);
    for (const subject of listings(entry)) {
      assert.ok(sourceSubjects.has(subject), `${combo.code} invented subject: ${subject}`);
      const family = subjectFamily(subject);
      assert.ok(family === 'common' || combo.families.includes(family), `${combo.code} wrong family: ${subject}`);
    }
    // Every Batch Year / semester of the source is present.
    assert.deepEqual(Object.keys(entry.specializations), Object.keys(osmaniaStreams[combo.sourceId].specializations));
  }
  const mscsSem1 = streams['b-sc-mscs'].specializations['2024'].semesters.sem1;
  assert.ok(mscsSem1.some(s => s.startsWith('Computer Science')));
  assert.ok(!mscsSem1.some(s => /^(Physics|Chemistry|Data Science|Electronics)\b/.test(s)));
  assert.ok(SKIPPED_STREAMS.length >= 5);
});

test('combination subject counts (listings with repeats / unique)', () => {
  const counts = Object.fromEntries(COMBINATION_STREAMS.map(combo => {
    const all = listings(streams[combo.id]);
    return [combo.code, [all.length, new Set(all).size]];
  }));
  assert.deepEqual(counts, {
    MSCS: [102, 86], MPC: [91, 72], MSDS: [97, 80],
    MPCS: [96, 79], MECS: [96, 78], BZC: [83, 69],
  });
});

test('combination selection resolves and paper scope points at source entry', () => {
  const tree = mergeAcademicCatalog({
    paper_count: 1,
    streams: [{ name: 'B.Sc Physical Science', paper_count: 1, specializations: [
      { name: 'Batch Year 2024', paper_count: 1, semesters: [
        { name: 'sem1', paper_count: 1, subjects: [{ name: 'Computer Science - Programming in C (OU)', paper_count: 1, real_paper_count: 1, demo_paper_count: 0 }] },
      ] },
    ] }],
  });
  const resolved = resolveAcademic(tree, {
    stream: 'b-sc-mscs', specialization: '2024', semester: 'sem1',
    subject: 'Computer Science - Programming in C (OU)',
  });
  assert.equal(resolved.stream.name, 'B.Sc MSCS');
  assert.equal(resolved.subject.paper_count, 1); // inherited from source entry
  assert.equal(academicScope(resolved).stream, 'B.Sc Physical Science');
  // Old selection still resolves to the collected entry, not the combination.
  assert.equal(resolveAcademic(tree, { stream: 'B.Sc Physical Science' }).stream.id, 'b-sc-physical-science');
});

test('navigator and picker expose course then stream levels', () => {
  const nav = readFileSync(new URL('../src/components/PYQNavigator.jsx', import.meta.url), 'utf8');
  assert.match(nav, /'courses'/);
  assert.match(nav, /Choose Stream/);
  assert.match(nav, /No subjects collected for this semester yet/);
  const picker = readFileSync(new URL('../src/components/AcademicPicker.jsx', import.meta.url), 'utf8');
  assert.match(picker, /data-academic-field="course"/);
  assert.match(picker, /'Stream'/);
});
