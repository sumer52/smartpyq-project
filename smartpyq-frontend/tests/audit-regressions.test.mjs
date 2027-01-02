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

test('UI-01..25 semantic foregrounds, contrast, Indic fonts', () => {
  const css = read('../src/index.css');
  assert.match(css, /--color-gray-100:#1E2A44/);
  assert.match(css, /--color-gray-200:#33415C/);
  assert.match(css, /Noto Sans Devanagari/);
  assert.match(css, /Noto Sans Telugu/);
  assert.match(css, /\.btn-primary[^{]*\{background:#D97706!important[^}]*color:#1E2A44!important/);
});
test('search distinguishes shown vs matched and samples practice only', () => {
  const src = read('../src/pages/SearchPage.jsx');
  assert.match(src, /showing \{papers\.length\} of/);
  assert.match(src, /Practice sample/);
  assert.match(src, /isDemoPaper\(paper\)/);
});
test('broad legacy courses are not duplicate cards', async () => {
  const { mergeAcademicCatalog, visibleCourseStreams } = await import('../src/lib/academicCatalog.js');
  const rows = mergeAcademicCatalog({ streams: [{ name: 'B.Sc', paper_count: 2, specializations: [] }, { name: 'B.Com', paper_count: 1, specializations: [] }] });
  assert.equal(rows.filter(r => r.legacyBroad).length, 2);
  assert.ok(!visibleCourseStreams(rows).some(r => ['B.Sc','B.Com'].includes(r.name)));
});
test('footer LinkedIn and policies use verified contacts', () => {
  assert.match(read('../src/components/Footer.jsx'), /linkedin\.com\/in\/1sumer\//);
  for (const f of ['CookiePolicyPage.jsx','PrivacyPage.jsx','TermsPage.jsx'])
    assert.doesNotMatch(read(`../src/pages/${f}`), /@(smartpyq\.com)/);
  assert.doesNotMatch(read('../src/pages/CookiePolicyPage.jsx'), /consent to the use of essential cookies/);
});
test('pale footer/study text contrast final', () => {
  const css = read('../src/index.css');
  assert.doesNotMatch(css, /\.study-contribute p[^}]*color:\s*#D8D2CA/);
  assert.doesNotMatch(css, /\.study-note\s*\{[^}]*#D8D2CA/);
  assert.match(css, /\.study-contribute p[^{]*\{color:#43506B!important\}/);
  assert.match(css, /\.study-note\{color:#55647E!important\}/);
  assert.match(css, /\.text-red-100[^{]*\{color:#B91C1C!important\}/);
  assert.doesNotMatch(read('../src/pages/HomePage.css'), /--study-muted:\s*#CFCAC3/);
});
test('AI empty state: no scroll, composer never overlaps papers list', () => {
  const css = read('../src/pages/AIPage.css');
  const fix = css.slice(css.indexOf('Empty-state overlap/clipping fix'));
  assert.match(fix, /\.ai-stage--empty\{justify-content:flex-start;[^}]*overflow:hidden\}/);
  assert.match(fix, /\.ai-stage--empty \.ai-conversation\{flex:1 1 auto;min-height:0;overflow:hidden/);
  assert.match(fix, /\.ai-stage--empty \.ai-welcome\{margin-block:0/);
  assert.match(fix, /\.ai-stage \.ai-composer\{position:relative;z-index:2;flex:0 0 auto\}/);
});
test('nav logo navy visible, versioned URL busts stale white-logo cache', () => {
  const svg = read('../public/smartpyq-logo.svg');
  assert.match(svg, /stroke="#1E2A44"/);
  assert.match(svg, /fill="#1E2A44"/);
  assert.doesNotMatch(svg, /#FFF8EC|#FFFFFF|fill="white"|stroke="white"/i);
  for (const f of ['../src/components/FuturisticHeader.jsx', '../src/pages/AIPage.jsx', '../src/components/Footer.jsx'])
    assert.match(read(f), /smartpyq-logo\.svg\?v=navy-20270102b/);
  assert.match(read('../public/sw.js'), /v9-smartpyq-logo-pdf-ai/);
  assert.match(read('../src/index.css'), /\.fh__logo-img,\.ai-mobile-brand img\{display:block;opacity:1!important;visibility:visible!important;filter:none!important/);
});

test('AI empty state: fits one screen, no scroll, composer pinned', () => {
  const css = readFileSync(new URL('../src/pages/AIPage.css', import.meta.url), 'utf8');
  assert.doesNotMatch(css, /\.ai-stage--empty \.ai-conversation \{ overflow: visible/);
  assert.match(css, /\.ai-stage--empty\{[^}]*overflow:hidden/);
  assert.match(css, /\.ai-stage--empty \.ai-conversation\{[^}]*overflow:hidden/);
  assert.match(css, /\.ai-stage--empty \.ai-available__papers\{display:none\}/);
  assert.match(css, /\.ai-stage--empty \.ai-welcome\{margin-block:0/);
  assert.doesNotMatch(css, /placeholder\{color:#7A8499/);
});
