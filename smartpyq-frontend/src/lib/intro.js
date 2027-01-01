// First-visit intro decision logic (pure, unit-tested in tests/intro.test.mjs).
//
// The intro is a short ~1-second logo overlay shown once per browser.
// It must never become a recurring splash: if we cannot prove this is the
// first visit (flag already set, or storage unreadable), we skip it.

export const INTRO_STORAGE_KEY = 'smartpyq:intro-seen:v1';

// Total on-screen time including the fade-out.
export const INTRO_DURATION_MS = 1000;
// Fade-out portion at the end of INTRO_DURATION_MS.
export const INTRO_FADE_MS = 180;

/**
 * Decide whether the intro should appear.
 * @param {{ storage?: Storage|null, prefersReducedMotion?: boolean }} opts
 * @returns {'show'|'skip-seen'|'skip-reduced-motion'|'skip-storage-unavailable'}
 */
export function decideIntro({ storage, prefersReducedMotion = false } = {}) {
  if (prefersReducedMotion) return 'skip-reduced-motion';
  if (!storage) return 'skip-storage-unavailable';
  try {
    return storage.getItem(INTRO_STORAGE_KEY) ? 'skip-seen' : 'show';
  } catch {
    // Private mode / blocked storage: cannot guarantee first-visit-only.
    return 'skip-storage-unavailable';
  }
}

/** Record that the intro has been dealt with, so it never shows again. */
export function markIntroSeen(storage) {
  if (!storage) return false;
  try {
    storage.setItem(INTRO_STORAGE_KEY, '1');
    return true;
  } catch {
    return false;
  }
}
