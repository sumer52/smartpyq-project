import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { getSyllabus } from '../src/data/syllabusData.js';
import { getPyqIndex } from '../src/data/pyqIndexData.js';
import { osmaniaStreams } from '../src/data/osmaniaCatalog.js';

test('syllabus matching uses whole-title variants, never suffixes', () => {
  assert.ok(getSyllabus('Accounting Standards (OU)'));
  assert.ok(getSyllabus('Web Technologies'));
  // "…Biochemistry" must not inherit the Chemistry syllabus by suffix.
  const biochem = getSyllabus('ANPH - Nutritional Biochemistry');
  assert.ok(biochem);
  assert.notDeepEqual(biochem, getSyllabus('Chemistry'));
  // Pharmacy Biochemistry has no collected syllabus; it must not borrow one.
  assert.equal(getSyllabus('Biochemistry'), null);
  assert.equal(getSyllabus('Definitely Not A Real Subject XYZ'), null);
  assert.equal(getSyllabus(''), null);
});

test('pyq index matching uses whole-title variants, never suffixes', () => {
  assert.ok(getPyqIndex('Mathematics - Linear Algebra'));
  assert.equal(getPyqIndex('Definitely Not A Real Subject XYZ'), null);
  assert.equal(getPyqIndex(''), null);
  assert.equal(getPyqIndex('ANPH - Nutritional Biochemistry'), null);
  assert.equal(getPyqIndex('Medicinal Chemistry-I'), null);
});

test('C and C++ never share syllabus or paper topics', () => {
  // Regression: stripping "+" normalized both titles to "programming in c",
  // so C++ showed the C syllabus and C showed C++ paper topics.
  const cSyllabus = getSyllabus('Computer Science - Programming in C (OU)');
  const cppSyllabus = getSyllabus('Computer Science - Programming in C++ (OU)');
  assert.ok(cSyllabus && cppSyllabus);
  assert.notDeepEqual(cSyllabus, cppSyllabus);
  assert.match(cppSyllabus.join(' '), /C\+\+/);
  const cPyq = getPyqIndex('Programming in C');
  assert.ok(cPyq);
  assert.doesNotMatch(`${cPyq.partA || ''} ${cPyq.partB || ''}`, /destructor/i);
});

test('safe normalization recovers legitimate matches', () => {
  const recoveredSyllabus = [
    'Physics - Mechanics and Oscillation', // data: Mechanics and Oscillations
    'Chemistry- Spectroscopy and Chromatography', // missing space before dash
    'Statistics - Statistical Inference (OU) (2024-2025)', // stacked decorations
    'Statistical Inference (OU)(2019-2020)',
    'Principles and Practices of Management', // data uses "&"
    'Financial Institutions and Markets (OU)',
    'Programming with C and C++ (OU)',
    'Applied Nutrition - Family and Community Nutrition', // data: Family & Community Nutrition
    'Social Psychology (Psychology)', // discipline tag
    'Basics of Data Analytics using Spreadsheet (Data Science)',
    'Indian Knowledge System (IKS)', // data: Indian Knowledge Systems
    'Featured Engineering (AI&ML)', // catalog typo, verified alias
    'Data Science Using Python', // data: Data Science with Python
    'Object Oriented Programming Using CPP', // data: ... with C++
    'Practice of Life and General Insurance (OU)', // data key typo "Generalinsurance"
    'History of India (From C.700 CE to 1526 CE) (History)',
    'Hindi (Paper-2)', // data: Hindi Paper-II: ...
    'Arabic (Paper-I)', // data: Arabic Paper-I: ...
  ];
  for (const subject of recoveredSyllabus) {
    assert.ok(getSyllabus(subject), `syllabus should match: ${subject}`);
  }
  const recoveredPyq = [
    'Fundamentals of Computers', // data: Fundamentals of Computer
    'Data Mining and Data Warehousing', // data title word order reversed
    'Analysis of Investment in Financial Assets', // data key has stray "and"
    'Performance Appraisal and Counseling', // data: Counselling
    'Human Resource Management (Public Administration)',
  ];
  for (const subject of recoveredPyq) {
    assert.ok(getPyqIndex(subject), `pyq index should match: ${subject}`);
  }
});

test('similar but different subjects stay unmatched', () => {
  // Generic language entries are one semester's content; they must not be
  // shown for every paper number.
  assert.equal(getSyllabus('General English (Paper-3)'), null);
  assert.equal(getSyllabus('Telugu (Paper-5)'), null);
  assert.equal(getSyllabus('Advanced Computer Networks'), null);
  assert.equal(getPyqIndex('Chemistry-I'), null);
  assert.equal(getSyllabus('Entrepreneur Development'), null);
  assert.equal(getSyllabus('Pharmaceutical Organic Chemistry-I'), null); // not collected
});

test('catalog coverage counts (unique subjects, whole-title matching)', () => {
  // Basis: 364 unique subject titles across 809 listings (with repeats).
  // True catalog matches — not data-entry counts (syllabus files hold 411
  // entries, PYQ index 234, including duplicates and non-catalog subjects).
  const listings = [];
  for (const course of Object.values(osmaniaStreams)) {
    for (const batchYear of Object.values(course.specializations || {})) {
      for (const subjects of Object.values(batchYear.semesters || {})) listings.push(...subjects);
    }
  }
  const unique = [...new Set(listings)];
  assert.equal(listings.length, 809);
  assert.equal(unique.length, 364);
  assert.equal(unique.filter((s) => getSyllabus(s)).length, 198);
  assert.equal(unique.filter((s) => getPyqIndex(s)).length, 140);
});

test('syllabus dialog and PYQ page share one collected-index section', () => {
  const navigator = readFileSync(new URL('../src/components/PYQNavigator.jsx', import.meta.url), 'utf8');
  assert.match(navigator, /const PyqIndexSection = /);
  assert.ok((navigator.match(/<PyqIndexSection/g) || []).length >= 3);
  assert.match(navigator, /Previous year paper — collected index/);
  assert.match(navigator, /full paper file is not in the PYQ library yet/);
  assert.match(navigator, /Exam month\/year not stated on the collected paper/);
  const headerPrint = navigator.indexOf('Print / save syllabus as PDF');
  const sampleSection = navigator.indexOf('aria-label="Sample paper"');
  assert.ok(headerPrint > -1 && headerPrint < sampleSection);
});

test('contribute catalogue counts render with spaces; contributor details structured', () => {
  const page = readFileSync(new URL('../src/pages/MySubmissionsPage.jsx', import.meta.url), 'utf8');
  assert.match(page, /\$\{CATALOG_COUNTS\.courses\} courses · \$\{CATALOG_COUNTS\.semesterPages\} semester pages · \$\{CATALOG_COUNTS\.listings\} subject listings/);
  assert.ok((page.match(/<ContributionDetails/g) || []).length >= 2);
  for (const label of ['Contributor', 'Course', 'Batch Year', 'Semester', 'Subject', 'Contributed', 'Paper year', 'Submitted']) {
    assert.match(page, new RegExp(`label="${label}"`));
  }
});
