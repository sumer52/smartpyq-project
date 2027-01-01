// Build-time sitemap + robots generator.
//
// The frontend is a static SPA, so there is no server to answer /sitemap.xml.
// Vercel serves real files before applying the index.html rewrite, so this
// script writes public/sitemap.xml (and public/robots.txt) at build time and
// the platform serves them as-is.
//
// Honesty rules for what gets submitted to search engines:
// - Only routes that actually resolve (no /practice — removed, it redirects).
// - Paper URLs only for REAL papers. The catalog is mostly labelled sample
//   papers; submitting ~2,300 placeholder pages would misrepresent the
//   library and bury the real papers. Sample paper pages are also noindex.
// - Subject/semester landing URLs only for scopes that contain at least one
//   real paper, generated from the live catalog so they grow automatically
//   as real papers are contributed and approved. Stream landing pages are
//   always included: they are linked from home/footer and label sample-only
//   slots as sample.
//
// The paper list comes from the backend. When the API is unreachable the build
// still succeeds: it warns and ships the static + stream pages only, because
// a broken sitemap must never block a deploy.
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { pyqData } from '../src/data/pyqData.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = path.resolve(HERE, '..', 'public');

const SITE_URL = (process.env.VITE_SITE_URL || 'https://smartpyq-project.vercel.app').replace(/\/+$/, '');
const BACKEND_URL = (process.env.VITE_BACKEND_URL || 'https://smartpyq-backend.onrender.com').replace(/\/+$/, '');

// Static routes that are worth indexing. Excluded on purpose: /admin*,
// /profile (per-visitor), /upload + /my-papers + /practice (redirects),
// /analysis-history (redirect/client state) and /error/* (never a destination).
export const STATIC_PAGES = [
  { path: '/', changefreq: 'daily', priority: '1.0' },
  { path: '/pyq', changefreq: 'daily', priority: '0.9' },
  { path: '/contribute', changefreq: 'weekly', priority: '0.8' },
  { path: '/repeated-questions', changefreq: 'weekly', priority: '0.8' },
  { path: '/search', changefreq: 'weekly', priority: '0.7' },
  { path: '/analyze', changefreq: 'weekly', priority: '0.7' },
  { path: '/intelligence', changefreq: 'weekly', priority: '0.6' },
  { path: '/ai', changefreq: 'monthly', priority: '0.6' },
  { path: '/faq', changefreq: 'monthly', priority: '0.4' },
  { path: '/contact', changefreq: 'yearly', priority: '0.3' },
  { path: '/privacy', changefreq: 'yearly', priority: '0.2' },
  { path: '/terms', changefreq: 'yearly', priority: '0.2' },
  { path: '/cookies', changefreq: 'yearly', priority: '0.2' },
  { path: '/accessibility', changefreq: 'yearly', priority: '0.2' },
  { path: '/acceptable-use', changefreq: 'yearly', priority: '0.2' },
];

const PER_PAGE = 100;
const MAX_PAGES = 50;
const TIMEOUT_MS = 20000;

const escapeXml = (value) => String(value)
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&apos;');

function parsePapers(payload) {
  if (Array.isArray(payload)) return payload;
  if (!payload || typeof payload !== 'object') return [];
  for (const key of ['papers', 'items', 'results', 'data']) {
    if (Array.isArray(payload[key])) return payload[key];
  }
  return [];
}

async function fetchApprovedPapers() {
  const papers = [];
  for (let page = 1; page <= MAX_PAGES; page += 1) {
    const url = `${BACKEND_URL}/api/v1/papers/?paper_status=approved&per_page=${PER_PAGE}&page=${page}`;
    const response = await fetch(url, {
      headers: { Accept: 'application/json' },
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!response.ok) {
      throw new Error(`GET ${url} -> HTTP ${response.status}`);
    }
    const batch = parsePapers(await response.json());
    papers.push(...batch);
    if (batch.length < PER_PAGE) break;
  }
  return papers;
}

// Stream landing pages from the bundled catalog (ids resolve in the library
// URL: /pyq?stream=bsc). These exist whether or not the backend answered.
export function streamLandingUrls(siteUrl = SITE_URL) {
  return Object.values(pyqData.streams).map((stream) => ({
    loc: `${siteUrl}/pyq?stream=${encodeURIComponent(stream.id)}`,
    changefreq: 'weekly',
    priority: '0.8',
  }));
}

const isRealPaper = (paper) => paper && paper.id !== undefined && paper.id !== null && paper.is_demo !== true;

// Real-paper URLs + the subject/semester landing scopes those papers prove
// are real. Sample papers contribute neither.
export function paperAndLandingUrls(papers, siteUrl = SITE_URL) {
  const seenPapers = new Set();
  const paperUrls = [];
  const scopes = new Map();
  for (const paper of papers || []) {
    if (!isRealPaper(paper) || seenPapers.has(paper.id)) continue;
    seenPapers.add(paper.id);
    paperUrls.push({
      loc: `${siteUrl}/paper/${paper.id}`,
      changefreq: 'monthly',
      priority: '0.8',
      lastmod: (paper.approved_at || paper.updated_at || paper.created_at || '').slice(0, 10) || undefined,
    });
    // Landing scopes: stream+specialization+semester, and +subject. Param
    // values come from the paper row itself, which is exactly what the
    // library URL resolver matches against.
    const base = new URLSearchParams();
    if (paper.stream) base.set('stream', paper.stream);
    if (paper.specialization) base.set('specialization', paper.specialization);
    if (paper.semester) base.set('semester', paper.semester);
    if (![...base.keys()].length) continue;
    const semesterPath = `/pyq?${base}`;
    if (!scopes.has(semesterPath)) {
      scopes.set(semesterPath, { loc: `${siteUrl}${semesterPath}`, changefreq: 'weekly', priority: '0.7' });
    }
    if (paper.subject) {
      const withSubject = new URLSearchParams(base);
      withSubject.set('subject', paper.subject);
      const subjectPath = `/pyq?${withSubject}`;
      if (!scopes.has(subjectPath)) {
        scopes.set(subjectPath, { loc: `${siteUrl}${subjectPath}`, changefreq: 'weekly', priority: '0.7' });
      }
    }
  }
  return { paperUrls, landingUrls: [...scopes.values()] };
}

export function buildSitemap(dynamicUrls, siteUrl = SITE_URL, today = new Date().toISOString().slice(0, 10)) {
  const entries = [
    ...STATIC_PAGES.map((page) => ({
      loc: `${siteUrl}${page.path}`,
      changefreq: page.changefreq,
      priority: page.priority,
      lastmod: today,
    })),
    ...dynamicUrls,
  ];
  const seen = new Set();
  const unique = entries.filter((entry) => {
    if (seen.has(entry.loc)) return false;
    seen.add(entry.loc);
    return true;
  });

  const body = unique
    .map((entry) => [
      '  <url>',
      `    <loc>${escapeXml(entry.loc)}</loc>`,
      entry.lastmod ? `    <lastmod>${entry.lastmod}</lastmod>` : null,
      entry.changefreq ? `    <changefreq>${entry.changefreq}</changefreq>` : null,
      entry.priority ? `    <priority>${entry.priority}</priority>` : null,
      '  </url>',
    ].filter(Boolean).join('\n'))
    .join('\n');

  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    body,
    '</urlset>',
    '',
  ].join('\n');
}

export function buildRobots(siteUrl = SITE_URL) {
  return [
    'User-agent: *',
    'Allow: /',
    'Disallow: /admin',
    'Disallow: /profile',
    'Disallow: /upload',
    'Disallow: /my-papers',
    'Disallow: /analysis-history',
    'Disallow: /error/',
    '',
    `Sitemap: ${siteUrl}/sitemap.xml`,
    '',
  ].join('\n');
}

async function main() {
  await mkdir(PUBLIC_DIR, { recursive: true });

  let dynamicUrls = streamLandingUrls();
  try {
    const papers = await fetchApprovedPapers();
    const { paperUrls, landingUrls } = paperAndLandingUrls(papers);
    const realCount = papers.filter(isRealPaper).length;
    console.log(
      `[sitemap] ${papers.length} approved paper(s) from ${BACKEND_URL}: ` +
      `${realCount} real (listed), ${papers.length - realCount} sample (not listed); ` +
      `${landingUrls.length} subject/semester landing URL(s)`,
    );
    dynamicUrls = [...dynamicUrls, ...landingUrls, ...paperUrls];
  } catch (error) {
    console.warn(
      `[sitemap] Could not reach the backend (${error?.message || error}). ` +
      'Writing static + stream pages only; paper URLs are missing from this build.',
    );
  }

  const sitemap = buildSitemap(dynamicUrls);
  await writeFile(path.join(PUBLIC_DIR, 'sitemap.xml'), sitemap, 'utf8');
  await writeFile(path.join(PUBLIC_DIR, 'robots.txt'), buildRobots(), 'utf8');
  console.log(`[sitemap] Wrote ${(sitemap.match(/<loc>/g) || []).length} URL(s) to public/sitemap.xml`);
}

// Run only when invoked directly (prebuild), not when imported by tests.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    // A generator failure must not break the deploy; say so loudly instead.
    console.warn(`[sitemap] Generation failed: ${error?.stack || error}`);
  });
}
