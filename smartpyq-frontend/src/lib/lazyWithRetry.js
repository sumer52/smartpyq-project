import { lazy } from 'react';

/**
 * Route-level code splitting with one recovery step.
 *
 * A deploy replaces every hashed chunk. A tab that was opened before the
 * deploy (or a service worker holding the previous shell) then asks for files
 * that no longer exist, so the dynamic import rejects and whichever lazy route
 * the visitor opens lands on the "This page hit a snag" boundary — one failure
 * per route, looking like several unrelated broken pages.
 *
 * A reload fixes it, because the new index.html points at the new chunk names,
 * so do that automatically once per failed chunk per session and only fall
 * through to the error boundary if the reload does not help.
 */

const RELOAD_KEY = 'smartpyq.chunk-reload';

// Only chunk-loading failures: a genuine network outage should not reload the
// page (that would lose whatever the visitor was doing, and change nothing).
const isStaleChunkError = (error) => {
  const message = String(error?.message || error || '');
  return /dynamically imported module|Importing a module script failed|Loading chunk \S+ failed|ChunkLoadError/i.test(message);
};

export const lazyWithRetry = (factory) =>
  lazy(() =>
    factory().catch((error) => {
      if (typeof window === 'undefined' || !isStaleChunkError(error)) throw error;

      const key = `${RELOAD_KEY}:${String(error?.message || 'chunk').slice(0, 120)}`;
      let alreadyRetried = false;
      try {
        alreadyRetried = sessionStorage.getItem(key) === '1';
        if (!alreadyRetried) sessionStorage.setItem(key, '1');
      } catch {
        /* private mode: fall through and let the boundary handle it */
      }
      if (alreadyRetried) throw error;

      window.location.reload();
      // Never resolve: the reload replaces this document. Returning a rejected
      // promise here would flash the error boundary on the way out.
      return new Promise(() => {});
    }),
  );

export default lazyWithRetry;
