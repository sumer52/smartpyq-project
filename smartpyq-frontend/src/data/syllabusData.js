import { officialSyllabus } from './officialSyllabus.js';
import { driveSyllabus } from './driveSyllabus.js';
// Collected syllabus text, keyed by exact subject title.
// Subjects not listed here show an honest "syllabus not collected yet" state
// with the exam pattern - syllabus is never invented.
export const examPatterns = {
  core: 'Part-A: answer any 8 of 12 short questions x 4 marks = 32. Part-B: 4 long questions x 12 marks = 48. Total 80 marks.',
  language: 'Part-A: short questions (typically 4 x 5 = 20). Part-B: long questions (typically 4 x 15 = 60). Total 80 marks.',
  pharmacy: 'Part-A: answer all 10 x 2 = 20. Part-B: any 2 x 10 = 20. Part-C: any 7 x 5 = 35. Total 75 marks.',
};

export const syllabusBySubject = {
  'Web Technologies': [
    'Unit I: Internet and Web, HTML basics, tags, tables, forms, frames.',
    'Unit II: CSS, JavaScript basics, DOM, events.',
    'Unit III: XML, DTD and schema, XSLT.',
    'Unit IV: PHP basics, forms, sessions and cookies.',
    'Unit V: MySQL with PHP, AJAX and jQuery introduction.',
  ],
  'Mathematical Foundations of Computer Science': [
    'Unit I: Sets, relations, functions.',
    'Unit II: Logic, propositions, predicates.',
    'Unit III: Combinatorics, permutations and combinations, recurrence relations.',
    'Unit IV: Graph theory basics, trees.',
    'Unit V: Algebraic structures, groups, Boolean algebra.',
  ],
  'Effective Communication': [
    'Unit I: Communication process, types, barriers.',
    'Unit II: Listening and speaking skills.',
    'Unit III: Reading and writing skills, note-making.',
    'Unit IV: Presentation, group discussion, interview skills.',
    'Unit V: Business correspondence, report writing.',
  ],
  'Programming in C': [
    'Unit I: C basics, data types, operators, input/output.',
    'Unit II: Control statements, functions.',
    'Unit III: Arrays, strings.',
    'Unit IV: Pointers, structures and unions.',
    'Unit V: File handling, preprocessor, dynamic memory.',
  ],
  'Computer Architecture': [
    'Unit I: Digital logic, number systems.',
    'Unit II: CPU organization, instruction set.',
    'Unit III: ALU and control unit, pipelining.',
    'Unit IV: Memory hierarchy, cache.',
    'Unit V: I/O organization, interrupts, DMA.',
  ],
  'Mathematics - Differential Equations': [
    'Unit I: Ordinary Differential Equations of First Order and First Degree.',
    'Unit II: Ordinary Differential Equations of First Order but not of First Degree.',
    'Unit III: Higher Order Linear Differential Equations with Constant Coefficients.',
    'Unit IV: Higher Order Linear Differential Equations with Non-Constant Coefficients.',
  ],
  'Statistics - Descriptive Statistics & Probability': [
    'Unit I: Descriptive Statistics.',
    'Unit II: Probability.',
    'Unit III: Random Variables.',
    'Unit IV: Mathematical Expectation.',
  ],
  'Fundamentals of Computers': [
    'Unit I: Computer introduction, components, input/output devices.',
    'Unit II: Operating system, memory, organization, software and hardware.',
    'Unit III: Internet, WWW, email, Drive, meeting apps.',
    'Unit IV: Word processing, spreadsheets, presentations, cyber security, emerging IT.',
  ],
  'Biotechnology - Biological Chemistry and Molecular Biology': [
    'Unit I: Biomolecules.',
    'Unit II: Enzymology.',
    'Unit III: Nucleic acids - replication, transcription, translation, gene regulation.',
    'Unit IV: Molecular biology techniques.',
  ],
  'History of India (From Earliest Times to C.700 CE) (History) (2026-2027)': [
    'Unit I: Sources, prehistoric period, Indus Valley Civilization.',
    'Unit II: Vedic age, Mahajanapadas, Mauryas.',
    'Unit III: Post-Mauryan period, Guptas.',
    'Unit IV: South India - Satavahanas, Cholas.',
    'Unit V: Culture, religion, art and architecture.',
  ],
  'Public Office Administration (Public Administration)': [
    'Unit I: Introduction - meaning, scope and importance of office; changing nature of public office; principles of office organization; digital transformation.',
    'Unit II: Office Organization and Management - office planning; accommodation and layout; environment; maintenance.',
  ],
};

const norm = (v) => (v || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

// Catalog titles carry decorations the collected syllabus keys do not:
// "Accounting Standards (OU)", "Computer Science - Database Management
// Systems", "BCA - Java Programming". Match on whole-title variants only.
// Suffix matching is deliberately NOT used: it showed the Chemistry syllabus
// for "Nutritional Biochemistry" (…biochemistry ends with "chemistry").
export const titleVariants = (title) => {
  if (!title) return [];
  const cleaned = String(title).trim()
    .replace(/\s*\((?:OU|R?\d{4}(?:-\d{2,4})?|20\d\d-\d\d)\)\s*$/i, '');
  const parts = [cleaned, cleaned.replace(/^BCA\s*-\s*/i, '')];
  if (cleaned.includes(' - ')) {
    parts.push(cleaned.split(' - ').slice(1).join(' - '));
    parts.push(cleaned.split(' - ').pop());
  }
  return [...new Set(parts.map(norm).filter((v) => v.length >= 4))];
};

const syllabusIndex = new Map();
for (const source of [syllabusBySubject, driveSyllabus, officialSyllabus]) {
  for (const [key, value] of Object.entries(source)) {
    for (const variant of titleVariants(key)) {
      if (!syllabusIndex.has(variant)) syllabusIndex.set(variant, value);
    }
  }
}

export const getSyllabus = (subjectName) => {
  if (!subjectName) return null;
  if (syllabusBySubject[subjectName]) return syllabusBySubject[subjectName];
  for (const variant of titleVariants(subjectName)) {
    const hit = syllabusIndex.get(variant);
    if (hit) return hit;
  }
  return null;
};

export const patternForSubject = (subjectName, streamName) => {
  if (/pharmacy|pharmaceutics|pharmacology|pharmacognosy/i.test(subjectName || '') || streamName === 'B.Pharmacy') return examPatterns.pharmacy;
  if (/english|telugu|hindi|sanskrit|arabic|urdu/i.test(subjectName || '')) return examPatterns.language;
  return examPatterns.core;
};
