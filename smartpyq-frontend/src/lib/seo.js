// Per-page <head> management without a dependency.
//
// This is a client-rendered SPA: search engines run the JS and see these
// values, but link-preview crawlers that do not run JS still read the static
// index.html tags. Keep both honest — the defaults live in index.html, and
// this hook overrides them for the page currently mounted, restoring the
// previous values when the page unmounts.
//
// routeMetaFor() is the single registry of title/description/canonical for
// every route (App.jsx applies it on navigation). Paper detail pages set
// their own meta (title/description depend on the loaded paper), so the
// registry returns null for /paper/:id.
import { useEffect } from 'react';
import { getStreams } from '../data/pyqData.js';

export const SITE_URL = (import.meta.env?.VITE_SITE_URL || 'https://smartpyq-project.vercel.app').replace(/\/+$/, '');

export const SITE_NAME = 'SmartPYQ';

export const DEFAULT_TITLE = 'SmartPYQ — Osmania University Previous-Year Papers';
export const DEFAULT_DESCRIPTION =
  'Osmania University previous-year question papers: browse, search questions, and see which questions repeat. Real papers and sample papers are labelled separately.';

export const absoluteUrl = (path = '/') => `${SITE_URL}${path.startsWith('/') ? path : `/${path}`}`;

/** Set a meta tag's content and return an undo function. The undo only
 *  restores when the tag still holds the value this call set, so a page
 *  that set its own meta in the meantime (paper detail) is never clobbered
 *  by the route-level cleanup running after it. */
function setMeta(attribute, key, content) {
  let element = document.head.querySelector(`meta[${attribute}="${key}"]`);
  const created = !element;
  if (!element) {
    element = document.createElement('meta');
    element.setAttribute(attribute, key);
    document.head.appendChild(element);
  }
  const previous = element.getAttribute('content');
  element.setAttribute('content', content);
  return () => {
    if (element.getAttribute('content') !== content) return;
    if (created) element.remove();
    else if (previous === null) element.removeAttribute('content');
    else element.setAttribute('content', previous);
  };
}

/** Set the canonical link and return an undo function (guarded, as above). */
function setCanonical(href) {
  let element = document.head.querySelector('link[rel="canonical"]');
  const created = !element;
  if (!element) {
    element = document.createElement('link');
    element.setAttribute('rel', 'canonical');
    document.head.appendChild(element);
  }
  const previous = element.getAttribute('href');
  element.setAttribute('href', href);
  return () => {
    if (element.getAttribute('href') !== href) return;
    if (created) element.remove();
    else if (previous) element.setAttribute('href', previous);
    else element.removeAttribute('href');
  };
}

/** Replace the page's JSON-LD block; returns an undo function. */
function setJsonLd(data) {
  const ID = 'page-structured-data';
  document.getElementById(ID)?.remove();
  if (!data) return () => {};
  const script = document.createElement('script');
  script.type = 'application/ld+json';
  script.id = ID;
  script.textContent = JSON.stringify(data);
  document.head.appendChild(script);
  return () => {
    if (document.getElementById(ID) === script) script.remove();
  };
}

/**
 * Apply per-page metadata.
 *
 * @param {object} meta
 * @param {string} meta.title       Page title (site name is appended).
 * @param {string} meta.description Meta description.
 * @param {string} meta.path        Canonical path on this site, e.g. "/paper/12".
 * @param {string} [meta.type]      og:type, "article" for content pages.
 * @param {object} [meta.jsonLd]    Structured data for this page.
 * @param {boolean} [meta.noindex]  Keep the page out of search results.
 */
export function usePageMeta({ title, description, path, type = 'website', jsonLd, noindex = false } = {}) {
  useEffect(() => {
    if (!title) return undefined;
    const fullTitle = title.includes(SITE_NAME) ? title : `${title} | ${SITE_NAME}`;
    const previousTitle = document.title;
    document.title = fullTitle;

    const url = absoluteUrl(path || (typeof window !== 'undefined' ? window.location.pathname : '/'));
    const desc = description || DEFAULT_DESCRIPTION;
    const undos = [
      setMeta('name', 'description', desc),
      setMeta('name', 'robots', noindex ? 'noindex, follow' : 'index, follow'),
      setMeta('property', 'og:type', type),
      setMeta('property', 'og:title', fullTitle),
      setMeta('property', 'og:description', desc),
      setMeta('property', 'og:url', url),
      setMeta('name', 'twitter:card', 'summary_large_image'),
      setMeta('name', 'twitter:title', fullTitle),
      setMeta('name', 'twitter:description', desc),
      setCanonical(url),
      setJsonLd(jsonLd),
    ];

    return () => {
      if (document.title === fullTitle) document.title = previousTitle;
      // Undo in reverse so duplicated tags restore cleanly.
      for (const undo of undos.reverse()) undo();
    };
    // jsonLd is rebuilt on every render of the caller; compare by content to
    // avoid re-running this effect on unrelated state changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, description, path, type, noindex, JSON.stringify(jsonLd)]);
}

// ─── Route meta registry ────────────────────────────────────────────────────

const breadcrumbLd = (label, path) => ({
  '@context': 'https://schema.org',
  '@type': 'BreadcrumbList',
  itemListElement: [
    { '@type': 'ListItem', position: 1, name: 'Home', item: absoluteUrl('/') },
    { '@type': 'ListItem', position: 2, name: label, item: absoluteUrl(path) },
  ],
});

const page = (title, description, path, extra = {}) => ({
  title, description, path, jsonLd: breadcrumbLd(title, path), ...extra,
});

// Static routes. Descriptions stay honest about the catalog: most slots are
// sample-only today, real papers are labelled, and no count is overstated.
const STATIC_ROUTES = {
  '/': {
    title: DEFAULT_TITLE,
    description: DEFAULT_DESCRIPTION,
    path: '/',
  },
  '/pyq': page(
    'PYQ Library — Osmania University Papers by Course',
    'Browse Osmania University previous-year papers by course, specialization, semester and subject. Sample-only slots are labelled Sample; real papers come first.',
    '/pyq',
  ),
  '/repeated-questions': page(
    'Repeated Questions',
    'See which Osmania University exam questions repeat across years, with the source papers as evidence. Sample papers are excluded from the evidence.',
    '/repeated-questions',
  ),
  '/search': page(
    'Search Papers & Questions',
    'Search Osmania University previous-year papers and extracted questions by subject, topic or year on SmartPYQ.',
    '/search',
  ),
  '/ai': page(
    'AI Study Assistant',
    'Ask subject questions and get revision help in English, Hindi, Hinglish or Telugu, grounded in the papers available on SmartPYQ.',
    '/ai',
  ),
  '/contribute': page(
    'Contribute a Paper',
    'Have a real Osmania University question paper? Upload a PDF or clear photos — no account needed. An admin reviews every upload before it becomes public.',
    '/contribute',
  ),
  '/analyze': page(
    'Analyze PYQs',
    'Analyze real Osmania University papers for repeated questions, marks distribution and year coverage before your exam.',
    '/analyze',
  ),
  '/intelligence': page(
    'Corpus Insights',
    'Question patterns across the real papers in the SmartPYQ library — topics, marks and repetition, with sample papers excluded.',
    '/intelligence',
  ),
  '/faq': page('Frequently Asked Questions', 'Common questions about SmartPYQ: papers, sample papers, uploads, review and the AI assistant.', '/faq'),
  '/contact': page('Contact', 'Contact the SmartPYQ team about papers, uploads or problems with the site.', '/contact'),
  '/report-issue': page('Report an Issue', 'Report a wrong paper, broken page or other problem on SmartPYQ.', '/report-issue'),
  '/privacy': page('Privacy Policy', 'How SmartPYQ handles your data.', '/privacy'),
  '/terms': page('Terms of Service', 'The terms for using SmartPYQ.', '/terms'),
  '/cookies': page('Cookie Policy', 'How SmartPYQ uses cookies and local storage.', '/cookies'),
  '/accessibility': page('Accessibility Statement', 'Accessibility of SmartPYQ and how to report a barrier.', '/accessibility'),
  '/acceptable-use': page('Acceptable Use Policy', 'Acceptable use of SmartPYQ, including paper uploads.', '/acceptable-use'),
};

// Private / per-visitor / redirecting routes: correct title, never indexed,
// canonical points at the real destination where one exists.
const NOINDEX_ROUTES = {
  '/profile': { title: 'Profile', description: 'Your SmartPYQ profile, saved papers and activity.', path: '/profile', noindex: true },
  '/admin': { title: 'Admin Dashboard', description: 'SmartPYQ administration.', path: '/admin', noindex: true },
  '/admin/login': { title: 'Admin Login', description: 'SmartPYQ admin sign-in.', path: '/admin/login', noindex: true },
  '/admin/answers': { title: 'Answer Management', description: 'SmartPYQ answer management.', path: '/admin/answers', noindex: true },
  '/admin/upload': { title: 'Upload a Paper (Admin)', description: 'Admin paper upload for SmartPYQ.', path: '/admin/upload', noindex: true },
  '/practice': { title: 'PYQ Library', description: STATIC_ROUTES['/pyq'].description, path: '/pyq', noindex: true },
  '/upload': { title: 'Contribute a Paper', description: STATIC_ROUTES['/contribute'].description, path: '/contribute', noindex: true },
  '/my-papers': { title: 'Contribute a Paper', description: STATIC_ROUTES['/contribute'].description, path: '/contribute', noindex: true },
};

const slug = (value) => String(value || '').toLowerCase().replace(/[^a-z0-9]/g, '');

// Resolve a /pyq scope param (catalog id "bsc" or display name "B.Sc") to the
// display name students search for; unknown values pass through trimmed.
function streamDisplayName(value) {
  const streams = getStreams();
  const byId = streams[String(value || '').toLowerCase()];
  if (byId) return byId.displayName;
  const match = Object.values(streams).find((s) => slug(s.displayName) === slug(value) || slug(s.name) === slug(value));
  return match ? match.displayName : String(value || '').trim();
}

const prettySemester = (value) => {
  const match = /^sem(?:ester)?\s*(\d+)$/i.exec(String(value || '').trim());
  return match ? `Semester ${match[1]}` : String(value || '').trim();
};

// Subject/semester landing views of the library. The canonical keeps only
// the academic scope params (in a fixed order) so shared links with extra
// tracking/search params consolidate onto one URL; a free-text search view
// canonicals to the library and stays out of the index.
function pyqMeta(params) {
  const q = params.get('q');
  if (q) {
    return { ...STATIC_ROUTES['/pyq'], title: `Search: ${q}`, noindex: true };
  }
  const stream = params.get('stream');
  const specialization = params.get('specialization');
  const semester = params.get('semester');
  const subject = params.get('subject');
  const year = params.get('year');
  if (!stream && !specialization && !semester && !subject) return STATIC_ROUTES['/pyq'];

  const canonical = new URLSearchParams();
  if (stream) canonical.set('stream', stream);
  if (specialization) canonical.set('specialization', specialization);
  if (semester) canonical.set('semester', semester);
  if (subject) canonical.set('subject', subject);
  if (year) canonical.set('year', year);
  const path = `/pyq?${canonical}`;

  const scopeParts = [
    stream && streamDisplayName(stream),
    specialization && specialization.trim(),
    semester && prettySemester(semester),
  ].filter(Boolean);
  const scope = scopeParts.join(' ');
  const title = subject
    ? `${subject.trim()}${scope ? ` — ${scope}` : ''} Previous-Year Papers`
    : `${scope} Previous-Year Papers`;
  const description =
    `Osmania University previous-year papers${subject ? ` for ${subject.trim()}` : ''}` +
    `${scope ? ` (${scope})` : ''}${year ? `, ${year}` : ''} on SmartPYQ. ` +
    'Real papers come first; slots without a real paper yet show a labelled sample paper.';
  return page(title, description, path);
}

/**
 * Meta for a route, or null when the page sets its own (paper detail).
 * @param {string} pathname
 * @param {string|URLSearchParams} [search] query string or params
 */
export function routeMetaFor(pathname, search = '') {
  const path = `/${String(pathname || '/').replace(/^\/+|\/+$/g, '')}`.replace(/^\/$/, '/');
  if (/^\/paper\/[^/]+$/.test(path)) return null;
  if (/^\/error\/[^/]+$/.test(path)) {
    return { title: 'Error', description: 'Something went wrong on SmartPYQ.', path, noindex: true };
  }
  const params = search instanceof URLSearchParams ? search : new URLSearchParams(search || '');
  if (path === '/pyq') return pyqMeta(params);
  if (path === '/search' && params.get('q')) {
    // Search-result URLs are per-visitor; canonical is the search page.
    return { ...STATIC_ROUTES['/search'], title: `Search: ${params.get('q')}`, noindex: true };
  }
  if (STATIC_ROUTES[path]) return STATIC_ROUTES[path];
  if (NOINDEX_ROUTES[path]) return NOINDEX_ROUTES[path];
  return {
    title: 'Page Not Found',
    description: 'This page is not on SmartPYQ. Browse the PYQ library instead.',
    path,
    noindex: true,
  };
}

export default usePageMeta;
