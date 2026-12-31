const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const base = process.env.AUDIT_URL || 'http://127.0.0.1:4173';

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const context = await browser.newContext({ viewport: { width: 375, height: 844 }, reducedMotion: 'reduce', serviceWorkers: 'block' });
  let fallback = false;
  await context.route(process.env.SMARTPYQ_FIXTURE_API || 'https://smartpyq-backend.onrender.com/**', route => {
    const path = new URL(route.request().url()).pathname;
    let data = { papers: [], items: [], total: 0 };
    if (path.endsWith('/catalog')) data = { paper_count: 0, streams: [] };
    else if (path.endsWith('/search')) data = { query: 'Java', terms: ['Java'], papers: [], questions: [] };
    else if (path.endsWith('/questions')) data = fallback ? [] : [
      { id: 1, subject: 'Java', question_text: 'Explain the JVM.', question_number: 1, paper_id: 7 },
    ];
    else if (path.endsWith('/questions/1/detail')) data = { answer_type: 'text', answer_text: 'The JVM executes Java bytecode.' };
    return route.fulfill({ json: data, headers: { 'access-control-allow-origin': '*' } });
  });
  await context.route('https://fonts.googleapis.com/**', r => r.abort());
  await context.route('https://fonts.gstatic.com/**', r => r.abort());
  try {
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    let scripts = [];
    page.on('request', req => { if (req.resourceType() === 'script') scripts.push(req.url()); });
    await page.goto(base + '/', { waitUntil: 'networkidle' });
    await page.getByRole('heading', { level: 1 }).waitFor();
    assert(!scripts.some(s => /\/motion-[^/]+\.js/.test(s)), 'Homepage must not fetch motion runtime');
    await page.goto(base + '/search?q=Java', { waitUntil: 'networkidle' });
    await page.getByRole('heading', { name: 'Search papers & questions' }).waitFor();
    assert(!scripts.some(s => /\/motion-[^/]+\.js/.test(s)), 'Search must not fetch motion runtime');
    scripts = [];
    await page.goto(base + '/practice', { waitUntil: 'networkidle' });
    await page.getByText('Explain the JVM.', { exact: true }).waitFor();
    assert(!scripts.some(s => /\/(practiceQuestions|AnswerView)-[^/]+\.js/.test(s)), 'Live practice must defer fallback bank and rich answer viewer');
    await page.getByRole('button', { name: 'Show Answer' }).click();
    await page.getByText('The JVM executes Java bytecode.', { exact: true }).waitFor();
    assert(scripts.some(s => /\/AnswerView-/.test(s)), 'Answer viewer must load on demand');
    fallback = true;
    scripts = [];
    await page.goto(base + '/practice', { waitUntil: 'networkidle' });
    await page.getByText(/Showing the built-in practice set/).waitFor();
    assert(scripts.some(s => /\/practiceQuestions-/.test(s)), 'Empty live library must load labeled fallback bank');
    assert.deepEqual(errors, []);
    console.log('PASS: home/search motion deferral, live practice, teacher answer, labeled fallback (375px, reduced motion)');
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
