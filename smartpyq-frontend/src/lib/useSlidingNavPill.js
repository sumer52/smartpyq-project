import { useEffect, useRef } from 'react';

// Variable-width tabs only. The equal-width phone nav uses pure CSS, with
// no geometry reads. Observe visible desktop tabs after layout, and collect
// all measurements before changing styles. Keep the CSS active-state fallback.
export function useSlidingNavPill(pathname, variant, mediaQuery) {
  const navRef = useRef(null);
  useEffect(() => {
    const nav = navRef.current;
    if (!nav) return;
    const media = mediaQuery ? window.matchMedia(mediaQuery) : null;
    let measureFrame = 0;
    let animateFrame = 0;
    let observer;
    let previous = '';
    const reset = () => {
      nav.dataset.pillReady = 'false';
      nav.dataset.pillAnimated = 'false';
      previous = '';
    };
    const measure = () => {
      if (media && !media.matches) return;
      const active = nav.querySelector('[aria-current="page"], [role="tab"][aria-selected="true"]');
      if (!active) { reset(); return; }
      const x = active.offsetLeft;
      const y = active.offsetTop;
      const w = active.offsetWidth;
      const h = active.offsetHeight;
      if (!w || !h) { reset(); return; }
      const geometry = [x, y, w, h].join(',');
      if (geometry === previous) return;
      previous = geometry;
      nav.style.setProperty('--pill-x', x + 'px');
      nav.style.setProperty('--pill-y', y + 'px');
      nav.style.setProperty('--pill-w', w + 'px');
      nav.style.setProperty('--pill-h', h + 'px');
      nav.dataset.pillReady = 'true';
      if (nav.dataset.pillAnimated !== 'true') {
        cancelAnimationFrame(animateFrame);
        animateFrame = requestAnimationFrame(() => { nav.dataset.pillAnimated = 'true'; });
      }
    };
    const schedule = () => {
      if (measureFrame || (media && !media.matches)) return;
      measureFrame = requestAnimationFrame(() => { measureFrame = 0; measure(); });
    };
    const enable = () => {
      observer?.disconnect();
      observer = undefined;
      cancelAnimationFrame(measureFrame);
      measureFrame = 0;
      if (media && !media.matches) { reset(); return; }
      if (typeof ResizeObserver !== 'undefined') {
        // Initial delivery and later size changes occur after layout.
        observer = new ResizeObserver(measure);
        observer.observe(nav);
        Array.from(nav.children).filter(el => el.matches('a,button')).forEach(el => observer.observe(el));
      } else schedule();
    };
    enable();
    media?.addEventListener('change', enable);
    window.addEventListener('resize', schedule, { passive: true });
    return () => {
      cancelAnimationFrame(measureFrame);
      cancelAnimationFrame(animateFrame);
      observer?.disconnect();
      media?.removeEventListener('change', enable);
      window.removeEventListener('resize', schedule);
    };
  }, [pathname, variant, mediaQuery]);
  return navRef;
}
