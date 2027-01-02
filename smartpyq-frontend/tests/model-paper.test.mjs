import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const read = (rel) => readFileSync(join(root, rel), 'utf8');

const walk = (dir) => readdirSync(dir).flatMap((name) => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? walk(path) : [path];
});

test('model papers: badge and notice say Model, honestly not real', () => {
  assert.match(read('src/components/DemoBadge.jsx'), />\s*Model\s*</);
  assert.match(read('src/lib/demoPaper.js'), /DEMO_NOTICE = 'Model paper — not a real Osmania University paper\.'/);
});

test('model papers: no visible Sample-paper labelling left in the frontend', () => {
  const offenders = walk(join(root, 'src'))
    .filter((path) => /\.(jsx|js)$/.test(path) && !path.includes('officialSyllabus') && !path.includes('driveSyllabus') && !path.includes('pyqIndexData'))
    .filter((path) => /Sample paper|Sample only|sample papers/.test(readFileSync(path, 'utf8')));
  assert.deepEqual(offenders, []);
});

test('model papers: every subject gets a model paper section in the syllabus dialog', () => {
  const navigator = read('src/components/PYQNavigator.jsx');
  assert.match(navigator, /const ModelPaperSection = /);
  // Rendered unconditionally in the dialog — not gated on syllabus existing.
  assert.match(navigator, /<ModelPaperSection subject=\{syllabusSubject\} units=\{units\} pyq=\{pyq\} \/>/);
  assert.doesNotMatch(navigator, /\{syllabus && \(\s*<section aria-label="Model paper"/);
  // Syllabus first, then previous-paper topics, then an honest outline.
  assert.match(navigator, /Built from the syllabus units above/);
  assert.match(navigator, /Built from the previous-paper topics/);
  assert.match(navigator, /model-paper outline for the subject/);
  assert.match(navigator, /not a real Osmania University paper/);
});

test('look-good checklist: no text below 12px in components', () => {
  const offenders = walk(join(root, 'src'))
    .filter((path) => /\.(jsx|css)$/.test(path))
    .filter((path) => /text-\[1[01]px\]|font-size:\s*1[01]px/.test(readFileSync(path, 'utf8')));
  assert.deepEqual(offenders, []);
});

test('look-good checklist: contact form supports autofill', () => {
  const contact = read('src/pages/ContactPage.jsx');
  assert.match(contact, /autoComplete="name"/);
  assert.match(contact, /autoComplete="email"/);
});

test('admin: honest stats labels, no green gradient button, queue error is not empty', () => {
  const admin = read('src/pages/admin/AdminDashboardPage.jsx');
  assert.doesNotMatch(admin, /from-emerald-500 to-accent/);
  assert.match(admin, /All paper records/);
  assert.match(admin, /AI analysis runs/);
  assert.match(admin, /approved, model excluded/);
  assert.match(admin, /queue could not be loaded/);
  assert.match(admin, /Retry loading queue/);
});
