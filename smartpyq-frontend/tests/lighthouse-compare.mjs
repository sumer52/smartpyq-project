/** Alternate baseline/candidate on the same runner, with fresh Chrome for
 * each navigation. Use medians rather than a single noisy performance score. */
import lighthouse from 'lighthouse';
import desktopConfig from 'lighthouse/core/config/desktop-config.js';
import { launch } from 'chrome-launcher';
import { mkdirSync, writeFileSync } from 'node:fs';

const origins = { baseline: process.env.BASELINE_URL, candidate: process.env.CANDIDATE_URL };
for (const value of Object.values(origins)) {
  const url = new URL(value);
  if (url.protocol !== 'https:' || url.pathname !== '/' || url.search || url.hash || url.username || url.password) {
    throw new Error('Provide HTTPS origins without paths, query strings, or credentials.');
  }
}
const factor = process.env.AUDIT_FORM_FACTOR || 'mobile';
if (!['mobile', 'desktop'].includes(factor)) throw new Error('Invalid form factor');
const output = process.env.AUDIT_OUTPUT || 'reports';
const routes = process.argv.slice(2).length ? process.argv.slice(2) : ['/', '/search?q=Java', '/practice'];
if (routes.some(route => !route.startsWith('/') || route.startsWith('//'))) throw new Error('Provide relative app routes');
mkdirSync(output, { recursive: true });
const results = [];
let failed = false;
const median = values => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];

for (const path of routes) for (let round = 1; round <= 3; round++) {
  for (const name of round % 2 ? ['baseline', 'candidate'] : ['candidate', 'baseline']) {
    let chrome;
    try {
      chrome = await launch({
        chromePath: process.env.CHROME_PATH || undefined,
        chromeFlags: ['--headless', '--no-sandbox', '--disable-dev-shm-usage'],
      });
      const url = new URL(path, origins[name]).href;
      const result = await lighthouse(url, {
        port: chrome.port, output: 'json', logLevel: 'error',
      }, factor === 'desktop' ? desktopConfig : undefined);
      const lhr = result.lhr;
      if (lhr.configSettings.formFactor !== factor || lhr.configSettings.screenEmulation.mobile !== (factor === 'mobile')) {
        throw new Error('Lighthouse form-factor mismatch');
      }
      const id = path === '/' ? 'home' : path.replace(/[^a-zA-Z0-9]+/g, '-').replace(/^-|-$/g, '');
      writeFileSync(`${output}/${factor}-${id}-${name}-${round}.json`, result.report);
      if (lhr.runtimeError || new URL(lhr.finalDisplayedUrl).origin !== new URL(url).origin) {
        throw new Error(lhr.runtimeError?.message || 'Unexpected navigation origin');
      }
      const data = {
        name, path, round, factor,
        performance: Math.round(100 * lhr.categories.performance.score),
        accessibility: Math.round(100 * lhr.categories.accessibility.score),
        bestPractices: Math.round(100 * lhr.categories['best-practices'].score),
        seo: Math.round(100 * lhr.categories.seo.score),
        agentic: Math.round(100 * (lhr.categories['agentic-browsing']?.score ?? 0)),
        llmsTxt: lhr.audits['llms-txt']?.score ?? null,
        ardSchema: lhr.audits['ard-schema']?.score ?? null,
        lcp: Math.round(lhr.audits['largest-contentful-paint'].numericValue),
        tbt: Math.round(lhr.audits['total-blocking-time'].numericValue),
        cls: lhr.audits['cumulative-layout-shift'].numericValue,
      };
      results.push(data);
      console.log('SAMPLE', JSON.stringify(data));
    } catch (error) {
      failed = true;
      console.error('ERROR', name, path, round, error.message);
    } finally {
      if (chrome) await chrome.kill();
    }
  }
}
const summaries = [];
for (const path of routes) for (const name of Object.keys(origins)) {
  const samples = results.filter(r => r.name === name && r.path === path);
  if (samples.length !== 3) { failed = true; continue; }
  const metrics = Object.fromEntries(['performance','accessibility','bestPractices','seo','agentic','llmsTxt','ardSchema','lcp','tbt','cls'].map(key => [key, median(samples.map(s => s[key]))]));
  const summary = { path, name, factor, samples: samples.length, ...metrics };
  summaries.push(summary);
  console.log('MEDIAN', JSON.stringify(summary));
}
writeFileSync(`${output}/medians.json`, JSON.stringify(summaries, null, 2));
if (failed) process.exitCode = 1;
