import React, { createContext, useCallback, useContext, lazy, Suspense, useMemo, useRef, useState } from 'react';
import { BACKEND_URL } from '../../lib/backendUrl';
const SmartPYQIntro = lazy(() => import('./SmartPYQIntro'));

const STORAGE_KEY = 'smartpyq_intro_seen';
const IntroExperienceContext = createContext(null);

// Privacy-friendly analytics: anonymous aggregate counters only. The backend
// stores a daily (event_type, scene) count — no IDs, IPs, user agents, or
// cookies. Fire-and-forget: analytics must never delay or break the intro.
// Beacons MUST target the backend origin explicitly: sendBeacon cannot be
// relied on for CORS, and a relative path would hit the Vercel domain (which
// has no such route — 405/404) instead of the FastAPI backend.
const trackIntroEvent = (eventType, scene = 0) => {
  if (!BACKEND_URL) return; // degraded mode: no backend, no beacons
  try {
    const payload = JSON.stringify({ event_type: eventType, scene });
    const url = `${BACKEND_URL}/api/v1/intro-analytics/event`;
    if (navigator.sendBeacon) {
      navigator.sendBeacon(url, new Blob([payload], { type: 'application/json' }));
    } else {
      fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: payload,
        keepalive: true,
      }).catch(() => { /* analytics are best-effort */ });
    }
  } catch { /* analytics must never break the intro */ }
};

class IntroErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { failed: false };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch() {
    this.props.onFailure?.();
  }

  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export function IntroExperienceProvider({ children }) {
  const [showIntro, setShowIntro] = useState(false);
  const [replayToken, setReplayToken] = useState(0);
  // One analytics event per first-visit session; replays and double-fires
  // (finish racing an error-boundary crash) stay out of the stats.
  const firstWatchRef = useRef(false);
  const openingRef = useRef(false);

  const completeIntro = useCallback(() => {
    try { localStorage.setItem(STORAGE_KEY, 'true'); } catch { /* storage may be unavailable */ }
    openingRef.current = false;
    setShowIntro(false);
  }, []);

  // The introduction is optional rather than an automatic interstitial.
  // Count only the first opted-in viewing; returning visitors can still replay.
  const handleIntroFinish = useCallback((reason, scene = 0) => {
    if (firstWatchRef.current) {
      firstWatchRef.current = false;
      trackIntroEvent(reason, scene);
    }
    completeIntro();
  }, [completeIntro]);

  const replayIntro = useCallback(() => {
    if (openingRef.current) return;
    openingRef.current = true;
    try { firstWatchRef.current = localStorage.getItem(STORAGE_KEY) !== 'true'; }
    catch { firstWatchRef.current = false; }
    if (firstWatchRef.current) trackIntroEvent('viewed');
    setReplayToken(value => value + 1);
    setShowIntro(true);
  }, []);

  const value = useMemo(() => ({ replayIntro }), [replayIntro]);

  return (
    <IntroExperienceContext.Provider value={value}>
      {children}
      {showIntro && (
        <IntroErrorBoundary key={replayToken} onFailure={() => handleIntroFinish('skipped', 0)}>
          <Suspense fallback={<div className="intro-loading" role="status">Loading intro… <button type="button" onClick={() => handleIntroFinish('skipped')}>Cancel</button></div>}>
            <SmartPYQIntro onFinish={handleIntroFinish} />
          </Suspense>
        </IntroErrorBoundary>
      )}
    </IntroExperienceContext.Provider>
  );
}

export function useSmartPYQIntro() {
  const context = useContext(IntroExperienceContext);
  if (!context) throw new Error('useSmartPYQIntro must be used within IntroExperienceProvider');
  return context;
}

/** Null-safe variant for components (e.g. the footer) that may render outside the provider. */
export function useSmartPYQIntroSafe() {
  return useContext(IntroExperienceContext) ?? null;
}
