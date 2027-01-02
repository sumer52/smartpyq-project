import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('AnalysisPage imports every icon it renders (ArrowLeft/Download crash)', () => {
  const src = read('../src/pages/AnalysisPage.jsx');
  assert.match(src, /import \{[^}]*ArrowLeft[^}]*Download[^}]*\} from 'lucide-react'/);
});

test('ProfilePage imports FileText', () => {
  assert.match(read('../src/pages/ProfilePage.jsx'), /FileText,\s*\n\} from 'lucide-react'/);
});

test('no fabricated community contributions are published', async () => {
  const { contributions } = await import('../src/data/contributions.js');
  assert.deepEqual(contributions, []);
  assert.doesNotMatch(read('../src/pages/MySubmissionsPage.jsx'), /Community contributions/);
});
