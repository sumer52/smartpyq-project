import { useEffect, useRef, useState } from 'react';
import { decideIntro, markIntroSeen, INTRO_DURATION_MS, INTRO_FADE_MS } from '../lib/intro';

// Short ~1-second logo intro, first visit only (user decision 2027-01-01).
//
// - Decorative only: aria-hidden, no focusable elements, focus is never
//   moved or trapped; screen readers go straight to the page content.
// - Content renders underneath from the start, so loading is not blocked
//   and dismissing the fixed overlay causes no layout shift.
// - Tap/click anywhere or any key press skips it instantly.
// - prefers-reduced-motion: never shown (and marked seen, so it does not
//   pop up on a later visit if the setting changes).
// - No replay button, no mascot: the wordmark + paper-icon logo plus one
//   clear purpose line (the point of the intro — a first-time visitor
//   should instantly know what the site is for), in the existing dark
//   theme colours. The same purpose is in the page heading underneath,
//   so the overlay stays aria-hidden and never interrupts assistive tech.
export default function FirstVisitIntro() {
  const [phase, setPhase] = useState(() => {
    if (typeof window === 'undefined') return 'done';
    const decision = decideIntro({
      storage: window.localStorage,
      prefersReducedMotion: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    });
    if (decision === 'skip-reduced-motion') markIntroSeen(window.localStorage);
    return decision === 'show' ? 'showing' : 'done';
  });
  const timers = useRef([]);
  const initiallyShowing = useRef(phase === 'showing');

  useEffect(() => {
    if (!initiallyShowing.current) return undefined;
    // Mark seen as soon as it appears: a reload mid-intro must not replay it.
    markIntroSeen(window.localStorage);

    const dismiss = () => setPhase('done');
    const startFade = () => setPhase((p) => (p === 'showing' ? 'leaving' : p));

    timers.current = [
      setTimeout(startFade, INTRO_DURATION_MS - INTRO_FADE_MS),
      setTimeout(dismiss, INTRO_DURATION_MS),
    ];
    window.addEventListener('keydown', dismiss);
    return () => {
      timers.current.forEach(clearTimeout);
      window.removeEventListener('keydown', dismiss);
    };
  }, []);

  if (phase === 'done') return null;

  return (
    <div
      className={`first-intro${phase === 'leaving' ? ' first-intro--leaving' : ''}`}
      aria-hidden="true"
      onPointerDown={() => setPhase('done')}
    >
      <img
        src="/smartpyq-logo.svg?v=navy-20270102b"
        alt=""
        width="178"
        height="40"
        className="first-intro__logo"
        draggable="false"
      />
      <p className="first-intro__purpose">Osmania University previous-year papers</p>
      <p className="first-intro__sub">Find papers. Prepare smarter.</p>
    </div>
  );
}
