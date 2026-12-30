/* SmartPYQ service worker — installed-app start, offline shell only.
 *
 * Cached: the app shell, the brand assets and the fonts, so a cold start works
 * with no connection. Not cached, not even intercepted: anything under /api/
 * (the answer the network gives is the only answer) and every other origin.
 *
 * Strategy
 *   navigation      network-first, cached shell as the offline fallback
 *   /assets/*       cache-first (content-hashed, immutable URLs)
 *   other static    stale-while-revalidate (so a re-branded logo still updates)
 *   fonts           stale-while-revalidate (including Google Fonts)
 */
// Bump on a release that must not be served from an older cached shell: the
// activate handler deletes every smartpyq-* cache that is not in `keep`.
const VERSION = 'v6-smartpyq-responsive-study-desk';
const SHELL_CACHE = `smartpyq-shell-${VERSION}`;
const RUNTIME_CACHE = `smartpyq-runtime-${VERSION}`;

const SHELL_ASSETS = [
  '/index.html',
  '/site.webmanifest',
  '/smartpyq-logo.svg',
  '/smartpyq-mark.svg',
  '/fonts/oxanium-latin.woff2',
  '/icon-192.png',
  '/icon-512.png',
  '/apple-touch-icon.png',
  '/favicon.ico',
];

const FONT_HOSTS = new Set(['fonts.googleapis.com', 'fonts.gstatic.com']);
const STATIC_DESTINATIONS = new Set(['script', 'style', 'font', 'image', 'manifest']);

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL_CACHE);
    // Cache entries one by one: addAll() fails the whole install if a single
    // URL 404s, which would leave the app without an offline shell at all.
    await Promise.all(SHELL_ASSETS.map(async (url) => {
      try {
        await cache.add(new Request(url, { cache: 'reload' }));
      } catch {
        /* a missing optional asset must not block activation */
      }
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = new Set([SHELL_CACHE, RUNTIME_CACHE]);
    const names = await caches.keys();
    await Promise.all(
      names
        .filter((name) => name.startsWith('smartpyq-') && !keep.has(name))
        .map((name) => caches.delete(name)),
    );
    await self.clients.claim();
  })());
});

async function networkFirst(request) {
  try {
    const response = await fetch(request);
    if (response && response.ok) {
      const cache = await caches.open(SHELL_CACHE);
      await cache.put('/index.html', response.clone());
    }
    return response;
  } catch {
    const cached = (await caches.match('/index.html')) || (await caches.match('/'));
    return cached || Response.error();
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(RUNTIME_CACHE);
  const hit = await cache.match(request);
  if (hit) return hit;
  const response = await fetch(request);
  if (response && response.ok) await cache.put(request, response.clone());
  return response;
}

async function staleWhileRevalidate(request) {
  const cache = await caches.open(RUNTIME_CACHE);
  const hit = await cache.match(request);
  const fresh = fetch(request)
    .then(async (response) => {
      if (response && response.ok) await cache.put(request, response.clone());
      return response;
    })
    .catch(() => null);

  if (hit) return hit;
  const response = await fresh;
  return response || Response.error();
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);

  // API traffic is never intercepted: no cache read, no cache write.
  if (url.pathname.startsWith('/api/')) return;

  if (url.origin !== self.location.origin) {
    // Only font CDNs are cached; the API origin and third parties stay untouched.
    if (FONT_HOSTS.has(url.hostname)) {
      event.respondWith(staleWhileRevalidate(request));
    }
    return;
  }

  if (request.mode === 'navigate') {
    event.respondWith(networkFirst(request));
    return;
  }

  if (!STATIC_DESTINATIONS.has(request.destination)) return;

  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(cacheFirst(request));
    return;
  }
  event.respondWith(staleWhileRevalidate(request));
});

