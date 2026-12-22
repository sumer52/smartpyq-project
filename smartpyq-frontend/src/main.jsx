import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'
import './study-desk.css'

// Check for reduced motion preference
const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// Set CSS custom property for motion preference
if (prefersReducedMotion) {
  document.documentElement.style.setProperty('--motion-reduce', '1');
} else {
  document.documentElement.style.setProperty('--motion-reduce', '0');
}

// Add motion preference listener for dynamic changes
window.matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', (e) => {
  document.documentElement.style.setProperty('--motion-reduce', e.matches ? '1' : '0');
});

// Disable the right-click context menu site-wide (product decision).
// Scope is deliberately narrow: only the context menu is suppressed —
// keyboard DevTools shortcuts (F12, Ctrl+Shift+I/J, Ctrl+U), text
// selection, and copying all keep working.
document.addEventListener('contextmenu', (e) => e.preventDefault());

// Landing-page chunk prefetch. The router loads HomePage with a dynamic
// import, which cannot start until the main bundle has been parsed and run —
// a whole extra round trip before anything above the fold can paint (on a 4G
// phone that was most of the gap between first paint and the hero). Starting
// the same import here downloads the chunk in parallel with the app bundle;
// the router's later import() resolves against this one, so nothing loads
// twice. Non-landing routes are untouched.
if (window.location.pathname === '/') {
  import('./pages/HomePage').catch(() => {});
}

// Installed-app behaviour: cache the shell, brand assets and fonts so a cold
// start works offline (public/sw.js never touches /api/). Production only — a
// cached shell in development would fight HMR and hide new code behind an old
// bundle.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    // A page that is already controlled is running the shell the old worker
    // installed: when the replacement takes over, reload once so the visitor
    // is not left on a stale bundle (that looked like "the buttons stopped
    // working" after a deploy). A first install also fires controllerchange,
    // which must not reload.
    const hadController = !!navigator.serviceWorker.controller;
    let reloading = false;
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (!hadController || reloading) return;
      reloading = true;
      window.location.reload();
    });
    // updateViaCache: 'none' keeps sw.js itself out of the HTTP cache, so a
    // deploy is noticed on the next visit instead of up to a day later.
    navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' })
      .then((registration) => registration.update().catch(() => {}))
      .catch(() => {
        /* offline shell is an enhancement: ignore registration failures */
      });
  });
}

// app:ready handshake — reveal the app over the static splash.
//
// The splash is a full-screen, click-blocking overlay at z-index 9999, so it
// MUST always be lifted. Two rAFs guarantee the first commit has painted
// before [data-app-ready] flips (no flash of empty page), but rAF does not
// fire at all in a background/hidden tab and can be throttled — which used to
// leave the splash on screen forever, blocking every click on the site
// underneath. So: reveal on paint when visible, plus a hard deadline and a
// visibility-change fallback.
let appRevealed = false;
const reveal = () => {
  if (appRevealed) return;
  appRevealed = true;
  document.documentElement.setAttribute('data-app-ready', '');
  document.getElementById('splash')?.remove();
};

const revealApp = () => {
  if (document.hidden) {
    reveal();
    return;
  }
  requestAnimationFrame(() => requestAnimationFrame(reveal));
  // Deadline: never let a throttled frame callback keep the splash up.
  setTimeout(reveal, 1200);
};

document.addEventListener('visibilitychange', () => {
  if (!document.hidden) reveal();
});

try {
  ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  );
} finally {
  // Always lift the splash, even when a page throws during the first render:
  // the route error boundary still renders a usable page underneath, and the
  // splash would otherwise stay on top of it at z-index 9999. (In development
  // React re-throws a caught render error out of render(), which used to skip
  // the reveal entirely.)
  revealApp();
}