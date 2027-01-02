import test from 'node:test';
import assert from 'node:assert/strict';
import { getSyllabus } from '../src/data/syllabusData.js';
import { getPyqIndex } from '../src/data/pyqIndexData.js';

test('syllabus matching uses whole-title variants, never suffixes', () => {
  // Catalog decorations resolve to the collected syllabus.
  assert.ok(getSyllabus('Accounting Standards (OU)'));
  assert.ok(getSyllabus('Web Technologies'));
  // "…Biochemistry" must not inherit the Chemistry syllabus by suffix.
  const biochem = getSyllabus('ANPH - Nutritional Biochemistry');
  assert.ok(biochem);
  assert.notDeepEqual(biochem, getSyllabus('Chemistry'));
  // Unknown subjects stay honestly empty instead of borrowing a syllabus.
  assert.equal(getSyllabus('Definitely Not A Real Subject XYZ'), null);
  assert.equal(getSyllabus(''), null);
});

test('pyq index matching uses whole-title variants, never suffixes', () => {
  assert.ok(getPyqIndex('Mathematics - Linear Algebra'));
  assert.equal(getPyqIndex('Definitely Not A Real Subject XYZ'), null);
  assert.equal(getPyqIndex(''), null);
});
