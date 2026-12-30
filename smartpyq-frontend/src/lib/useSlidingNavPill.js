import { useLayoutEffect, useRef } from 'react';

// One persistent decorative capsule follows the actual current route.
// The absolutely positioned element does not affect link layout or hit targets.
export function useSlidingNavPill(pathname, variant) {
  const navRef = useRef(null);
  useLayoutEffect(() => {
    const nav = navRef.current;
    if (!nav) return;
    let frame = 0;
    const measure = () => {
      const active = nav.querySelector('[aria-current="page"], [role="tab"][aria-selected="true"]');
      if (!active || !active.offsetWidth || !nav.offsetWidth) {
        nav.dataset.pillReady = 'false';
        nav.dataset.pillAnimated = 'false';
        return;
      }
      nav.style.setProperty('--pill-x', active.offsetLeft + 'px');
      nav.style.setProperty('--pill-y', active.offsetTop + 'px');
      nav.style.setProperty('--pill-w', active.offsetWidth + 'px');
      nav.style.setProperty('--pill-h', active.offsetHeight + 'px');
      nav.dataset.pillReady = 'true';
      // Do not slide into position on the first paint or when changing breakpoints.
      if (nav.dataset.pillAnimated !== 'true') {
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(() => { nav.dataset.pillAnimated = 'true'; });
      }
    };
    measure();
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    observer?.observe(nav);
    Array.from(nav.children).filter(el => el.matches('a,button')).forEach(el => observer?.observe(el));
    window.addEventListener('resize', measure, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      observer?.disconnect();
      window.removeEventListener('resize', measure);
    };
  }, [pathname, variant]);
  return navRef;
}
