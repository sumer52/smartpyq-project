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
    else if (path.endsWith('/repeated-questions')) data = [
      { id: 17, subject: 'Java', frequency: 2, representative_text: 'Define inheritance.' },
    ];
    else if (path.endsWith('/repeated-questions/17')) data = {
      id: 17, subject: 'Java', frequency: 2, representative_text: 'Define inheritance.',
      years: [2024, 2025], evidence: [{ paper_year: 2024, paper_title: 'Fixture Java paper', question_text: 'Define inheritance.' }],
    };
    else if (path.endsWith('/chat/simple')) data = { response: '**Fixture answer**: $x^2$' };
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
    const contribute = page.getByRole('region', { name: 'Contribute to SmartPYQ' }).getByRole('link', { name: 'Contribute a paper' });
    await contribute.focus();
    assert(await contribute.evaluate(el => document.activeElement === el && el.getBoundingClientRect().top >= 0 && el.getBoundingClientRect().top < innerHeight), 'Offscreen contribution link remains keyboard reachable');
    scripts = [];
    await page.goto(base + '/search?q=Java', { waitUntil: 'networkidle' });
    await page.getByRole('heading', { name: 'Search papers & questions' }).waitFor();
    assert(!scripts.some(s => /\/motion-[^/]+\.js/.test(s)), 'Search must not fetch motion runtime');
    scripts = [];
    await page.goto(base + '/repeated-questions', { waitUntil: 'networkidle' });
    await page.getByRole('button', { name: /Define inheritance/ }).click();
    await page.getByRole('heading', { name: 'Evidence Across Years' }).waitFor();
    await page.getByText('Fixture Java paper', { exact: true }).waitFor();
    assert(!scripts.some(s => /\/motion-[^/]+\.js/.test(s)), 'Repeated questions must not fetch motion runtime');
    await page.getByRole('tab', { name: 'Analysis history' }).click();
    await page.getByText('No analyses yet', { exact: true }).waitFor();
    scripts = [];
    await page.goto(base + '/ai', { waitUntil: 'networkidle' });
    await page.getByRole('textbox', { name: 'Ask the AI assistant' }).waitFor();
    assert(!scripts.some(s => /\/(motion|ChatMarkdown)-[^/]+\.js/.test(s)), 'Idle AI must not download motion or Markdown');
    await page.getByRole('textbox', { name: 'Ask the AI assistant' }).fill('Explain the square of x.');
    await page.getByRole('button', { name: 'Send message' }).click();
    await page.locator('.ai-message-bubble strong').filter({ hasText: 'Fixture answer' }).waitFor();
    await page.locator('.ai-message-bubble .katex').waitFor();
    assert(scripts.some(s => /\/ChatMarkdown-/.test(s)), 'Markdown and math must render after answer');
    assert(!scripts.some(s => /\/motion-[^/]+\.js/.test(s)), 'AI response must remain independent of motion runtime');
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
    console.log('PASS: home keyboard navigation, home/search/repeated/AI motion deferral, AI Markdown and math, live practice, teacher answer, labeled fallback (375px, reduced motion)');
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
