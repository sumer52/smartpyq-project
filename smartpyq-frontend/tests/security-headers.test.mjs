import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// Regression: vercel.json shipped CSP/X-Frame-Options/etc. but no explicit
// Strict-Transport-Security. Production only had HSTS because Vercel adds it
// at the platform layer; pin it in config so it survives a host/config change
// and is reviewable in the repo. Value matches what production already sends.
test('vercel.json sends explicit HSTS and core security headers on all routes', () => {
  const config = JSON.parse(
    readFileSync(new URL('../vercel.json', import.meta.url), 'utf8'),
  );
  const global = config.headers.find((entry) => entry.source === '/(.*)');
  assert.ok(global, 'global /(.*) header block exists');
  const headers = Object.fromEntries(
    global.headers.map(({ key, value }) => [key, value]),
  );
  assert.equal(
    headers['Strict-Transport-Security'],
    'max-age=63072000; includeSubDomains; preload',
  );
  assert.match(headers['Content-Security-Policy'], /frame-ancestors 'none'/);
  assert.equal(headers['X-Frame-Options'], 'DENY');
  assert.equal(headers['X-Content-Type-Options'], 'nosniff');
  assert.equal(headers['Referrer-Policy'], 'strict-origin-when-cross-origin');
  assert.match(headers['Permissions-Policy'], /camera=\(\)/);
});
